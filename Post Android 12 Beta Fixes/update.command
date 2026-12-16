#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
/bin/sh ./update.sh
result=$?
read -r -p "Press Return to close. " _
exit "$result"
