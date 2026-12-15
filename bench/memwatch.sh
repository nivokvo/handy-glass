#!/bin/zsh
# usage: memwatch.sh <out.log> ; logs llama-server RSS, swap used, free % every 2s until killed
out=$1
while true; do
  rss=$(ps -axo rss,comm | awk '/llama-server/ {s+=$1} END {printf "%.0f", s/1024}')
  swap=$(sysctl -n vm.swapusage | awk '{print $6}')
  free=$(memory_pressure | awk -F': ' '/free percentage/ {print $2}')
  echo "$(date +%T) llm_rss_mb=$rss swap_used=$swap free=$free" >> "$out"
  sleep 2
done
