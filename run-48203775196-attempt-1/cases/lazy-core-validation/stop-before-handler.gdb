set pagination off
set confirm off
set print thread-events off
set startup-with-shell on
set debuginfod enabled off
set follow-fork-mode parent
set exec-wrapper /usr/bin/stdbuf -oL -eL
handle SIGPIPE nostop noprint pass
handle SIGSEGV stop print nopass
handle SIGABRT stop print nopass
start
printf "\nD2K3_GDB_STARTUP_READY\n"
continue
printf "\nD2K3_GDB_INFERIOR_STOP\n"
info program
bt 32
thread apply all bt 16
info registers
x/12i $pc-12
info proc mappings
quit
