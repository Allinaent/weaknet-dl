#!/bin/bash
# Weak Network Simulator for macOS using dnctl and pfctl
# Usage: sudo ./weaknet_simulator.sh [start|stop|status] [profile]

PROFILES=(
    "normal:0:0:0"
    "weak:256Kbit/s:100:5"
    "very_weak:64Kbit/s:300:15"
    "high_latency:1Mbit/s:500:2"
    "packet_loss:2Mbit/s:50:20"
    "unstable:512Kbit/s:200:10"
)

show_help() {
    echo "Weak Network Simulator for macOS"
    echo ""
    echo "Usage: sudo $0 [command] [profile]"
    echo ""
    echo "Commands:"
    echo "  start [profile]  - Start weak network simulation"
    echo "  stop             - Stop simulation and restore normal network"
    echo "  status           - Show current status"
    echo "  list             - List available profiles"
    echo ""
    echo "Profiles:"
    for profile in "${PROFILES[@]}"; do
        IFS=':' read -r name bandwidth delay loss <<< "$profile"
        printf "  %-15s Bandwidth: %-10s Delay: %-5s Loss: %s%%\n" "$name" "$bandwidth" "$delay" "$loss"
    done
    echo ""
    echo "Custom: sudo $0 start custom <bandwidth> <delay_ms> <loss%>"
    echo "Example: sudo $0 start weak"
}

list_profiles() {
    echo "Available Profiles:"
    for profile in "${PROFILES[@]}"; do
        IFS=':' read -r name bandwidth delay loss <<< "$profile"
        printf "  %-15s Bandwidth: %-10s Delay: %-5s Loss: %s%%\n" "$name" "$bandwidth" "$delay" "$loss"
    done
}

check_root() {
    if [ "$(id -u)" -ne 0 ]; then
        echo "Error: This script requires root privileges. Please run with sudo."
        exit 1
    fi
}

get_profile() {
    local profile_name=$1
    for profile in "${PROFILES[@]}"; do
        IFS=':' read -r name bandwidth delay loss <<< "$profile"
        if [ "$name" = "$profile_name" ]; then
            echo "$bandwidth:$delay:$loss"
            return
        fi
    done
    echo ""
}

start_simulation() {
    local profile=$1
    local bandwidth=$2
    local delay=$3
    local loss=$4

    echo "Starting weak network simulation..."
    echo "Profile: $profile"
    echo "Bandwidth: $bandwidth"
    echo "Delay: ${delay}ms"
    echo "Packet Loss: ${loss}%"

    # Enable IP forwarding
    sysctl -w net.inet.ip.forwarding=1 > /dev/null 2>&1

    # Create dummynet rules
    dnctl pipe 1 config bw "$bandwidth" delay "${delay}ms" plr "${loss}%" noerror
    dnctl pipe 2 config bw "$bandwidth" delay "${delay}ms" plr "${loss}%" noerror

    # Create pf configuration
    cat > /tmp/weaknet_pf.conf << EOF
dummynet in all pipe 1
dummynet out all pipe 2
EOF

    # Load pf configuration
    pfctl -f /tmp/weaknet_pf.conf > /dev/null 2>&1
    pfctl -e > /dev/null 2>&1

    # Save current state
    mkdir -p /tmp/weaknet
    echo "$profile:$bandwidth:$delay:$loss" > /tmp/weaknet/status

    echo ""
    echo "Weak network simulation started successfully!"
    echo "Use 'sudo $0 stop' to restore normal network."
}

stop_simulation() {
    echo "Stopping weak network simulation..."

    # Disable pf and flush rules
    pfctl -d > /dev/null 2>&1
    pfctl -f /etc/pf.conf > /dev/null 2>&1

    # Flush dummynet pipes
    dnctl -q flush

    # Restore IP forwarding
    sysctl -w net.inet.ip.forwarding=0 > /dev/null 2>&1

    # Clean up
    rm -rf /tmp/weaknet /tmp/weaknet_pf.conf

    echo "Network restored to normal."
}

show_status() {
    if [ -f /tmp/weaknet/status ]; then
        read -r status < /tmp/weaknet/status
        IFS=':' read -r profile bandwidth delay loss <<< "$status"
        echo "Weak network simulation is ACTIVE"
        echo "Profile: $profile"
        echo "Bandwidth: $bandwidth"
        echo "Delay: ${delay}ms"
        echo "Packet Loss: ${loss}%"
    else
        echo "Weak network simulation is NOT active"
    fi
}

# Main
case "${1:-help}" in
    start)
        check_root
        if [ "$2" = "custom" ]; then
            if [ -z "$3" ] || [ -z "$4" ] || [ -z "$5" ]; then
                echo "Error: Custom profile requires bandwidth, delay, and loss parameters"
                show_help
                exit 1
            fi
            start_simulation "custom" "$3" "$4" "$5"
        else
            profile_data=$(get_profile "${2:-weak}")
            if [ -z "$profile_data" ]; then
                echo "Error: Unknown profile '${2:-weak}'"
                list_profiles
                exit 1
            fi
            IFS=':' read -r bandwidth delay loss <<< "$profile_data"
            start_simulation "${2:-weak}" "$bandwidth" "$delay" "$loss"
        fi
        ;;
    stop)
        check_root
        stop_simulation
        ;;
    status)
        show_status
        ;;
    list)
        list_profiles
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo "Error: Unknown command '$1'"
        show_help
        exit 1
        ;;
esac
