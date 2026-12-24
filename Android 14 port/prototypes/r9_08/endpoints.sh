#!/bin/bash
set -euo pipefail
for f in extras/vendor/lib/{libacdbloader,libacdb-fts,libacdbrtac,libadiertac,libadm}.so guest/system/lib/{libfiioaqm,libtinyalsa,libtinycompress}.so; do
  strings "$f" | awk -v f="$(basename "$f")" '/^\/(dev|sys|proc)\//{print f "\t" $0}'
done | LC_ALL=C sort -u
