#!/usr/bin/python3
"""On-demand NetworkManager panel. Secrets are never written to disk by this app."""
import json
import os
import re
import subprocess
import threading
import uuid
from pathlib import Path

import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Gdk', '4.0')
gi.require_version('Pango', '1.0')
gi.require_version('Gtk4LayerShell', '1.0')
gi.require_version('NM', '1.0')
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer, NM, Pango

HERE = Path(__file__).resolve().parent
SEC = getattr(NM, '80211ApSecurityFlags')
AP_FLAGS = getattr(NM, '80211ApFlags')


def ssid_text(data):
    return data.get_data().decode('utf-8', 'replace') if data else ''


def security(ap):
    flags = ap.get_rsn_flags() | ap.get_wpa_flags()
    if flags & (SEC.KEY_MGMT_802_1X | SEC.KEY_MGMT_EAP_SUITE_B_192):
        return 'enterprise', 'Enterprise'
    if flags & SEC.KEY_MGMT_SAE:
        return 'sae', 'WPA3 / Personal'
    if flags & SEC.KEY_MGMT_PSK:
        return 'wpa-psk', 'WPA / Personal'
    if flags & (SEC.KEY_MGMT_OWE | SEC.KEY_MGMT_OWE_TM):
        return 'owe', 'Enhanced open'
    if ap.get_flags() & AP_FLAGS.PRIVACY or flags:
        return 'unsupported', 'Legacy security'
    return '', 'Open'


def label(text, style=None):
    widget = Gtk.Label(label=text, xalign=0)
    widget.set_ellipsize(Pango.EllipsizeMode.END)
    if style:
        widget.add_css_class(style)
    return widget


def button(text, action, style=None):
    widget = Gtk.Button(label=text)
    widget.connect('clicked', lambda *_: action())
    if style:
        widget.add_css_class(style)
    return widget


def box(vertical=False, spacing=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=spacing)


def profile(ssid, mode, hidden):
    connection = NM.SimpleConnection.new()
    setting = NM.SettingConnection.new()
    setting.set_property('id', ssid_text(ssid))
    setting.set_property('uuid', str(uuid.uuid4()))
    setting.set_property('type', '802-11-wireless')
    setting.add_permission('user', GLib.get_user_name(), None)
    # Password-protected networks require entry each time unless an existing
    # NetworkManager secret agent supplies it. Avoid unattended failed attempts.
    setting.set_property('autoconnect', mode not in ('sae', 'wpa-psk'))
    connection.add_setting(setting)
    wifi = NM.SettingWireless.new()
    wifi.set_property('ssid', ssid)
    wifi.set_property('mode', 'infrastructure')
    wifi.set_property('hidden', hidden)
    connection.add_setting(wifi)
    if mode:
        sec = NM.SettingWirelessSecurity.new()
        sec.set_property('key-mgmt', mode)
        if mode in ('sae', 'wpa-psk'):
            sec.set_property('psk-flags', NM.SettingSecretFlags.NOT_SAVED)
        connection.add_setting(sec)
    for setting_type in (NM.SettingIP4Config, NM.SettingIP6Config):
        ip = setting_type.new()
        ip.set_property('method', 'auto')
        connection.add_setting(ip)
    return connection


def activate_password(profile_uuid, iface, password, callback):
    """nmcli's own secret agent reads a RAM-only anonymous descriptor."""
    def worker():
        error = None
        try:
            fd = os.memfd_create('wifi-secret', os.MFD_CLOEXEC)
            try:
                os.write(fd, ('802-11-wireless-security.psk:' + password + '\n').encode())
                os.lseek(fd, 0, os.SEEK_SET)
                result = subprocess.run(
                    ['nmcli', '--wait', '65', 'connection', 'up', 'uuid', profile_uuid,
                     'ifname', iface, 'passwd-file', f'/proc/self/fd/{fd}'],
                    pass_fds=(fd,), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, timeout=75, check=False)
                if result.returncode:
                    error = 'Connection failed. Check the password, signal and network availability.'
            finally:
                os.close(fd)
        except (OSError, subprocess.TimeoutExpired):
            error = 'Connection could not finish. Try again or check NetworkManager.'
        GLib.idle_add(callback, error)
    threading.Thread(target=worker, daemon=True).start()


class Panel(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Wi-Fi')
        self.client = None
        self.device = None
        self.busy = False
        self.scanning = False
        self.saved_view = False
        self.signature = None
        self.form_open = False
        self.activation = None
        self.activation_deadline = 0
        self.scan_timestamp = None
        self.scan_deadline = 0
        Layer.init_for_window(self)
        Layer.set_namespace(self, 'dotfiles-wifi')
        Layer.set_layer(self, Layer.Layer.OVERLAY)
        Layer.set_anchor(self, Layer.Edge.TOP, True)
        Layer.set_anchor(self, Layer.Edge.RIGHT, True)
        Layer.set_margin(self, Layer.Edge.TOP, 8)
        Layer.set_margin(self, Layer.Edge.RIGHT, 12)
        Layer.set_keyboard_mode(self, Layer.KeyboardMode.ON_DEMAND)
        self.set_default_size(430, 550)
        self.add_css_class('wifi-window')
        root = box(True, 14)
        root.add_css_class('panel')
        self.set_child(root)
        header = box(spacing=12)
        title = box(True, 3)
        title.set_hexpand(True)
        title.append(label('Wi-Fi', 'title'))
        self.status = label('Loading NetworkManager…', 'muted')
        title.append(self.status)
        header.append(title)
        self.radio = Gtk.Switch(valign=Gtk.Align.CENTER, sensitive=False)
        self.radio.set_tooltip_text('Enable or disable Wi-Fi')
        self.radio.connect('state-set', self.toggle_radio)
        header.append(self.radio)
        header.append(button('×', self.close, 'icon-button'))
        root.append(header)
        self.banner = label('', 'feedback')
        self.banner.set_wrap(True)
        self.banner.set_ellipsize(Pango.EllipsizeMode.NONE)
        self.banner.set_visible(False)
        root.append(self.banner)
        self.adapter = Gtk.DropDown()
        self.adapter.set_visible(False)
        self.adapter.connect('notify::selected', self.select_adapter)
        root.append(self.adapter)
        tabs = box(spacing=6)
        self.nearby = button('Available', lambda: self.change_view(False), 'selected-tab')
        self.saved = button('Saved', lambda: self.change_view(True))
        for widget in (self.nearby, self.saved):
            widget.set_hexpand(True)
            tabs.append(widget)
        self.refresh = button('↻', self.scan, 'icon-button')
        self.refresh.set_tooltip_text('Refresh networks (Ctrl+R)')
        tabs.append(self.refresh)
        root.append(tabs)
        self.search = Gtk.SearchEntry(placeholder_text='Find a network')
        self.search.connect('search-changed', lambda *_: self.render(force=True))
        root.append(self.search)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class('networks')
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        scroll.set_child(self.list)
        root.append(scroll)
        self.form = box(True, 8)
        self.form.add_css_class('form')
        self.form.set_visible(False)
        root.append(self.form)
        self.hidden = button('＋  Join hidden network', self.hidden_form)
        root.append(self.hidden)
        controller = Gtk.EventControllerKey()
        controller.connect('key-pressed', self.key)
        self.add_controller(controller)
        NM.Client.new_async(None, self.ready)
        self.timer = GLib.timeout_add_seconds(2, self.tick)
        self.connect('close-request', self.on_close)

    def on_close(self, *_):
        if self.busy:
            self.feedback('Wait for the current connection operation to finish.')
            return True
        GLib.source_remove(self.timer)
        self.clear_form()
        return False

    def key(self, _controller, key, _code, modifiers):
        if key == Gdk.KEY_Escape:
            if self.form_open:
                self.clear_form()
            else:
                self.close()
            return True
        if key in (Gdk.KEY_r, Gdk.KEY_R) and modifiers & Gdk.ModifierType.CONTROL_MASK:
            self.scan()
            return True
        return False

    def feedback(self, text='', error=False):
        self.banner.set_label(text)
        self.banner.set_visible(bool(text))
        self.banner.remove_css_class('error')
        if error:
            self.banner.add_css_class('error')

    def ready(self, _source, result):
        try:
            self.client = NM.Client.new_finish(result)
        except GLib.Error:
            self.status.set_label('NetworkManager unavailable')
            self.feedback('Could not reach the network service.', True)
            return
        self.tick()
        self.scan()

    def select_adapter(self, *_):
        if not hasattr(self, 'devices'):
            return
        index = self.adapter.get_selected()
        self.device = self.devices[index] if index < len(self.devices) else None
        self.clear_form()
        self.render(force=True)

    def tick(self):
        if not self.client:
            return True
        devices = [d for d in self.client.get_devices() if isinstance(d, NM.DeviceWifi)]
        if devices != getattr(self, 'devices', None):
            old = self.device
            if old not in devices:
                self.scanning = False
                self.scan_timestamp = None
            self.devices = devices
            self.adapter.set_model(Gtk.StringList.new([d.get_iface() for d in devices]))
            self.device = old if old in devices else next((d for d in devices if d.get_active_access_point()), devices[0] if devices else None)
            if self.device:
                self.adapter.set_selected(devices.index(self.device))
            self.adapter.set_visible(len(devices) > 1)
        enabled = self.client.props.wireless_enabled
        hardware = self.client.props.wireless_hardware_enabled
        self.radio.handler_block_by_func(self.toggle_radio)
        self.radio.set_active(enabled)
        self.radio.handler_unblock_by_func(self.toggle_radio)
        available = self.client.get_nm_running() and bool(self.device) and hardware
        self.radio.set_sensitive(available and not self.busy)
        self.adapter.set_sensitive(not self.busy and not self.scanning)
        self.refresh.set_sensitive(available and enabled and not self.scanning and not self.busy)
        self.hidden.set_sensitive(available and enabled and not self.busy)
        if self.scanning and self.scan_timestamp is not None and self.device:
            if self.device.get_last_scan() > self.scan_timestamp:
                self.scanning = False
                self.scan_timestamp = None
                self.feedback()
            elif GLib.get_monotonic_time() > self.scan_deadline:
                self.scanning = False
                self.scan_timestamp = None
                self.feedback('Scan timed out. Showing cached networks.', True)
        if self.activation:
            active = self.activation
            state = active.get_state()
            if state == NM.ActiveConnectionState.ACTIVATED:
                self.activation = None
                self.finish(None)
            elif state == NM.ActiveConnectionState.DEACTIVATED:
                self.activation = None
                reason = self.device.get_state_reason().value_nick.replace('-', ' ') if self.device else 'adapter removed'
                self.finish('Connection failed: ' + reason + '.')
            elif GLib.get_monotonic_time() > self.activation_deadline:
                self.activation = None
                self.finish('Connection is taking longer than expected. Check network status.')
        active = self.device.get_active_access_point() if self.device else None
        if not self.client.get_nm_running():
            status = 'NetworkManager unavailable'
        elif not self.device:
            status = 'No Wi-Fi adapter detected'
        elif not hardware:
            status = 'Wi-Fi blocked by hardware'
        elif not enabled:
            status = 'Wi-Fi is off'
        elif self.device.get_state() == NM.DeviceState.UNMANAGED:
            status = 'Adapter is unmanaged'
        elif active and self.device.get_state() == NM.DeviceState.ACTIVATED:
            status = f'Connected · {ssid_text(active.get_ssid())}'
        elif self.busy:
            status = 'Working…'
        else:
            status = 'Ready to connect'
        self.status.set_label(status)
        self.render()
        return True

    def toggle_radio(self, _switch, enabled):
        if not self.client or self.busy:
            return True
        if enabled == self.client.props.wireless_enabled:
            return False
        def apply():
            self.begin('Enabling Wi-Fi…' if enabled else 'Turning Wi-Fi off…')
            def done(client, result):
                try:
                    client.dbus_set_property_finish(result)
                    self.finish(None)
                    GLib.timeout_add(500, self.after_radio)
                except GLib.Error:
                    self.finish('Wi-Fi state could not be changed. Check permissions or hardware blocking.')
            self.client.dbus_set_property('/org/freedesktop/NetworkManager',
                                          'org.freedesktop.NetworkManager', 'WirelessEnabled',
                                          GLib.Variant('b', enabled), 10000, None, done)
        if not enabled:
            self.confirm('Turn off Wi-Fi?', 'This disconnects all Wi-Fi adapters.', 'Turn off', apply)
        else:
            apply()
        return True

    def after_radio(self):
        self.tick()
        if self.client.props.wireless_enabled:
            self.scan()
        return False

    def scan(self):
        if not self.device or self.scanning or self.busy or not self.client.props.wireless_enabled:
            return
        self.scanning = True
        self.scan_timestamp = self.device.get_last_scan()
        self.scan_deadline = GLib.get_monotonic_time() + 20 * GLib.USEC_PER_SEC
        self.feedback('Scanning for nearby networks…')
        self.refresh.set_sensitive(False)
        self.device.request_scan_async(None, self.scan_done)

    def scan_done(self, device, result):
        try:
            device.request_scan_finish(result)
        except GLib.Error:
            self.scanning = False
            self.scan_timestamp = None
            self.feedback('Scan unavailable right now. Showing cached networks.', True)
        self.tick()

    def change_view(self, saved):
        self.saved_view = saved
        self.clear_form()
        self.nearby.remove_css_class('selected-tab')
        self.saved.remove_css_class('selected-tab')
        (self.saved if saved else self.nearby).add_css_class('selected-tab')
        self.render(force=True)

    def get_profiles(self):
        return [c for c in self.client.get_connections() if c.get_setting_wireless()] if self.client else []

    def render(self, force=False):
        if not self.client:
            return
        query = self.search.get_text().casefold()
        profiles = self.get_profiles()
        active = self.device.get_active_access_point() if self.device else None
        active_path = active.get_path() if active else None
        active_connection = self.device.get_active_connection() if self.device else None
        active_uuid = active_connection.get_uuid() if active_connection else None
        rows = []
        if self.saved_view:
            for conn in sorted(profiles, key=lambda c: (c.get_uuid() != active_uuid, c.get_id().casefold())):
                name = conn.get_id()
                if query in name.casefold():
                    sec = conn.get_setting_wireless_security()
                    rows.append((name, 'Saved · ' + ('Secured' if sec else 'Open'), -1, conn.get_uuid() == active_uuid, conn.get_uuid(), conn))
        elif self.device and self.client.props.wireless_enabled:
            grouped = {}
            for ap in self.device.get_access_points():
                ssid = ap.get_ssid()
                if not ssid or not ssid.get_size():
                    continue
                name = ssid_text(ssid)
                if query not in name.casefold():
                    continue
                mode, description = security(ap)
                key = (ssid.get_data(), mode)
                old = grouped.get(key)
                if not old or ap.get_path() == active_path or (old.get_path() != active_path and ap.get_strength() > old.get_strength()):
                    grouped[key] = ap
            for ap in grouped.values():
                mode, description = security(ap)
                saved = any(ap.connection_valid(c) for c in profiles)
                connected = ap.get_path() == active_path and self.device.get_state() == NM.DeviceState.ACTIVATED
                rows.append((ssid_text(ap.get_ssid()), description + (' · Saved' if saved else ''), ap.get_strength(), connected, ap.get_path(), ap))
            rows.sort(key=lambda r: (not r[3], -r[2], r[0].casefold()))
        signature = (self.saved_view, self.busy, tuple(r[:5] for r in rows))
        if signature == self.signature and not force:
            return
        # Preserve focus while signal values fluctuate. Rebuild on structural changes.
        structural = (self.saved_view, self.busy, tuple((r[0], r[1], r[3], r[4]) for r in rows))
        if not force and structural == getattr(self, 'structural', None):
            for row, strength in zip(self.signal_labels, (r[2] for r in rows)):
                row.set_label(f'{strength}%' if strength >= 0 else '')
            self.signature = signature
            return
        focused = self.get_focus()
        focused_key = next((key for key, widget in getattr(self, 'row_actions', {}).items() if widget == focused), None)
        self.signature, self.structural = signature, structural
        self.signal_labels = []
        self.row_actions = {}
        while self.list.get_first_child():
            self.list.remove(self.list.get_first_child())
        if not rows:
            empty = label('No matching networks' if query else ('No saved networks' if self.saved_view else 'No networks to show. Try refreshing.'), 'empty')
            self.list.append(empty)
        for name, description, strength, connected, _key, obj in rows:
            row = box(spacing=10)
            row.add_css_class('network-row')
            if connected:
                row.add_css_class('connected')
            level = 'excellent' if strength >= 75 else 'good' if strength >= 50 else 'ok' if strength >= 25 else 'weak'
            icon = Gtk.Image.new_from_icon_name(f'network-wireless-signal-{level}-symbolic' if strength >= 0 else 'network-wireless-symbolic')
            icon.set_pixel_size(22)
            row.append(icon)
            details = box(True, 3)
            details.set_hexpand(True)
            details.append(label(name, 'network-name'))
            details.append(label('Connected · ' + description.split(' · ')[0] if connected else description, 'muted'))
            row.append(details)
            signal = label(f'{strength}%' if strength >= 0 else '', 'muted')
            self.signal_labels.append(signal)
            row.append(signal)
            secured = obj.get_setting_wireless_security() is not None if self.saved_view else bool(security(obj)[0])
            lock = Gtk.Image.new_from_icon_name('changes-prevent-symbolic' if secured else 'changes-allow-symbolic')
            lock.set_tooltip_text('Secured network' if secured else 'Open network')
            lock.add_css_class('muted')
            row.append(lock)
            action = button('Manage' if self.saved_view else ('Disconnect' if connected else 'Connect'), lambda obj=obj, connected=connected: self.manage(obj) if self.saved_view else self.disconnect() if connected else self.join(obj))
            action.set_sensitive(not self.busy)
            row.append(action)
            self.row_actions[_key] = action
            self.list.append(row)
        if focused_key in self.row_actions:
            self.row_actions[focused_key].grab_focus()

    def clear_form(self):
        while self.form.get_first_child():
            self.form.remove(self.form.get_first_child())
        self.form.set_visible(False)
        self.form_open = False

    def show_form(self, title, description=''):
        self.clear_form()
        self.form_open = True
        self.form.set_visible(True)
        self.form.append(label(title, 'network-name'))
        if description:
            message = label(description, 'muted')
            message.set_ellipsize(Pango.EllipsizeMode.NONE)
            message.set_wrap(True)
            self.form.append(message)

    def actions(self, title, action, danger=False):
        line = box()
        cancel = button('Cancel', self.clear_form)
        cancel.set_hexpand(True)
        line.append(cancel)
        submit = button(title, action, 'danger' if danger else 'primary')
        submit.set_hexpand(True)
        line.append(submit)
        self.form.append(line)
        return submit

    def confirm(self, title, description, action_label, action):
        self.show_form(title, description)
        def go():
            self.clear_form()
            action()
        self.actions(action_label, go, True)
        self.form.get_last_child().get_first_child().grab_focus()

    def disconnect(self):
        device = self.device
        self.confirm('Disconnect Wi-Fi?', 'The current network connection will end.', 'Disconnect', lambda: self.run_async(device, 'disconnect'))

    def manage(self, conn):
        self.show_form(conn.get_id(), 'Saved network profile')
        row = box()
        connect = button('Connect', lambda: self.connect_saved(conn))
        connect.set_sensitive(bool(self.device and self.client.props.wireless_enabled and not self.busy))
        row.append(connect)
        sec = conn.get_setting_wireless_security()
        if sec and sec.get_key_mgmt() in ('wpa-psk', 'sae') and sec.get_psk_flags() & NM.SettingSecretFlags.NOT_SAVED:
            row.append(button('Enter password', lambda: self.password_form(conn.get_id(), lambda password: self.connect_saved(conn, password))))
        row.append(button('Forget', lambda: self.confirm('Forget this network?', 'NetworkManager will remove the saved profile. This may disconnect an active network.', 'Forget', lambda: self.run_async(conn, 'delete')), 'danger'))
        row.append(button('Cancel', self.clear_form))
        self.form.append(row)
        connect.grab_focus()

    def join(self, ap):
        profiles = [c for c in self.get_profiles() if ap.connection_valid(c)]
        if profiles:
            self.connect_saved(profiles[0])
            return
        mode, description = security(ap)
        if mode in ('enterprise', 'unsupported'):
            self.feedback(f'{description} needs a preconfigured NetworkManager profile.', True)
            return
        ssid = ap.get_ssid()
        if mode in ('wpa-psk', 'sae'):
            self.password_form(ssid_text(ssid), lambda password: self.create(ssid, mode, False, password))
        else:
            self.confirm(f'Connect to {ssid_text(ssid)}?', description, 'Connect', lambda: self.create(ssid, mode, False))

    def password_form(self, name, action):
        self.show_form(name, 'Password is used for this connection. You can enter it again from Saved.')
        password = Gtk.PasswordEntry(placeholder_text='Wi-Fi password', show_peek_icon=False)
        self.form.append(password)
        def submit():
            value = password.get_text()
            if not value or '\n' in value or '\r' in value:
                self.feedback('Enter a valid Wi-Fi password.', True)
                return
            password.set_text('')
            self.clear_form()
            action(value)
        self.actions('Connect', submit)
        password.connect('activate', lambda *_: submit())
        password.grab_focus()

    def hidden_form(self):
        self.show_form('Join hidden network', 'Enter the exact network name and security type.')
        name = Gtk.Entry(placeholder_text='Network name (SSID)')
        types = Gtk.DropDown.new_from_strings(['WPA / Personal', 'WPA3 / Personal', 'Open', 'Enhanced open'])
        self.form.append(name)
        self.form.append(types)
        def submit():
            raw = name.get_text().encode()
            if not 1 <= len(raw) <= 32:
                self.feedback('Network name must contain 1–32 bytes.', True)
                return
            ssid = GLib.Bytes.new(raw)
            mode = ['wpa-psk', 'sae', '', 'owe'][types.get_selected()]
            if mode in ('wpa-psk', 'sae'):
                self.password_form(ssid_text(ssid), lambda password: self.create(ssid, mode, True, password))
            else:
                self.clear_form()
                self.create(ssid, mode, True)
        self.actions('Continue', submit)
        name.grab_focus()

    def begin(self, message):
        self.clear_form()
        self.busy = True
        self.feedback(message)
        self.tick()

    def finish(self, error):
        self.busy = False
        self.feedback(error or '', bool(error))
        self.tick()
        return False

    def create(self, ssid, mode, hidden, password=None):
        if not self.device or self.busy:
            return
        self.begin('Creating network profile…')
        def added(client, result):
            try:
                saved = client.add_connection_finish(result)
            except GLib.Error:
                self.finish('Could not save the network profile. Check permissions and settings.')
                return
            self.busy = False
            self.connect_saved(saved, password)
        self.client.add_connection_async(profile(ssid, mode, hidden), True, None, added)

    def connect_saved(self, conn, password=None):
        if not self.device or self.busy or not self.client.props.wireless_enabled:
            return
        sec = conn.get_setting_wireless_security()
        if password is None and sec and sec.get_key_mgmt() in ('wpa-psk', 'sae') and sec.get_psk_flags() & NM.SettingSecretFlags.NOT_SAVED:
            self.password_form(conn.get_id(), lambda value: self.connect_saved(conn, value))
            return
        self.begin('Connecting…')
        if password is not None:
            activate_password(conn.get_uuid(), self.device.get_iface(), password, self.finish)
            return
        def activated(client, result):
            try:
                self.activation = client.activate_connection_finish(result)
                self.activation_deadline = GLib.get_monotonic_time() + 75 * GLib.USEC_PER_SEC
                self.tick()
            except GLib.Error:
                self.finish('Could not activate this profile. Check Saved for password entry.')
        self.client.activate_connection_async(conn, self.device, None, None, activated)

    def run_async(self, obj, operation):
        if self.busy:
            return
        self.begin('Disconnecting…' if operation == 'disconnect' else 'Removing saved profile…')
        def done(source, result):
            try:
                getattr(source, operation + '_finish')(result)
                self.finish(None)
            except GLib.Error:
                self.finish('NetworkManager rejected the operation. Check permissions or try again.')
        getattr(obj, operation + '_async')(None, done)


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='io.github.jadensmb.WifiPanel')

    def do_activate(self):
        window = self.get_active_window()
        if not window:
            colors = {'bg': '#181a20', 'surface': '#21242c', 'overlay': '#2c303a', 'subtle': '#5c6370', 'muted': '#8e94a0', 'text': '#dcdfe6', 'ok': '#8cc08c', 'error': '#e06c75', 'accent': '#6fa3ef', 'on_accent': '#181a20'}
            path = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache')) / 'theme/tokens.json'
            try:
                tokens = json.loads(path.read_text())
                colors.update({k: v for k, v in tokens.items() if k in colors and isinstance(v, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v)})
            except (OSError, ValueError, AttributeError):
                pass
            css = (HERE / 'style.css').read_text()
            for key, value in colors.items():
                css = css.replace(f'@{key}@', value)
            provider = Gtk.CssProvider()
            provider.load_from_string(css)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            window = Panel(self)
        window.present()


if __name__ == '__main__':
    App().run(None)
