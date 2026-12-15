#!/bin/bash
cd "$(dirname "$0")" || exit 1
/bin/bash ./install.sh
result=$?
read -r -p "Press Return to close. " _
exit "$result"
