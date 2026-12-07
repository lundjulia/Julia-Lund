#!/usr/bin/env bash
# Download B-roll candidates from a shared Google Drive folder by file id (no gdown, no pip needed).
# Usage: drive_dl.sh candidates.tsv out_dir      candidates.tsv: "<name><TAB><drive file id>" per line
# The confirm-free URL works for files of any size on a link-shared folder; the plain uc URL is the fallback.
set -u
tsv="$1"; out="$2"; mkdir -p "$out"; fails=0
dl() {
  curl -sL -o "$2" "https://drive.usercontent.google.com/download?id=$1&export=download&confirm=t"
  file "$2" | grep -q "QuickTime\|ISO Media\|MP4" && return 0
  curl -sL -o "$2" "https://drive.google.com/uc?export=download&id=$1&confirm=t"
  file "$2" | grep -q "QuickTime\|ISO Media\|MP4"
}
while IFS=$'\t' read -r name id; do
  [ -z "$name" ] && continue
  f="$out/$name.mov"
  if [ -s "$f" ] && file "$f" | grep -q "QuickTime\|ISO Media\|MP4"; then echo "have  $name"; continue; fi
  if dl "$id" "$f"; then echo "got   $name ($(du -h "$f" | cut -f1))"; else echo "FAIL  $name"; rm -f "$f"; fails=$((fails+1)); fi
done < "$tsv"
echo "done, $fails failures"; exit $fails
