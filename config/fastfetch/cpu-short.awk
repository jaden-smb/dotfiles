# Short CPU name for the narrow Fastfetch layouts: run by their "command" module as
#   awk -f cpu-short.awk /proc/cpuinfo
# "Intel(R) Core(TM) i5-1035G1 CPU @ 1.00GHz" with 8 threads -> "Intel i5-1035G1 (8T)".
# Trademarks, generation prefixes, clock speeds and graphics suffixes are dropped;
# the layouts still cut the result to their width with an ellipsis.
BEGIN { FS = "[ \t]*:[ \t]*" }
$1 == "model name" && name == "" { name = $2 }
$1 == "processor" { threads++ }
END {
    gsub(/\((R|r|TM|tm)\)/, "", name)
    gsub(/[0-9]+th Gen |Core\(TM\) |Core | CPU| Processor| @.*| with .*|[0-9]+-Core/, "", name)
    gsub(/  +/, " ", name)
    sub(/^ /, "", name); sub(/ $/, "", name)
    if (name == "") name = "Unknown CPU"
    printf "%s", name
    if (threads) printf " (%dT)", threads
    print ""
}
