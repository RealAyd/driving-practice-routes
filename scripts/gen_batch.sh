#!/bin/bash
# Usage: gen_batch.sh <batch-name> [<batch-name> ...]
# For each batch: commit the trigger, push, wait for the run, commit its output.
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
REPO=RealAyd/driving-practice-routes
S="${BATCH_WORK_DIR:-${TMPDIR:-/tmp}/routegen-batches}"; mkdir -p "$S"
push() { for b in route-library claude/uk-test-centres; do for i in 1 2 3 4; do git push -q origin HEAD:$b && break; sleep $((i*5)); done; done; }
for name in "$@"; do
  echo "=== batch $name $(date +%H:%M:%S)"
  if [ -n "$RUN" ]; then run=$RUN; RUN=""; echo "collecting run $run"; else
  n=$(grep -cv '^\s*\(#\|$\)' route-library/batches/$name.txt)
  git add route-library/batches/$name.txt
  git commit -q --allow-empty -m "Generate batch $name ($n libraries) [generate batch=$name]

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_011sitydSbr5HFAriF7UwwGT"
  sha=$(git rev-parse HEAD); push
  run=""
  for i in $(seq 60); do
    run=$(gh api "repos/$REPO/actions/runs?head_sha=$sha" --jq '.workflow_runs[] | select(.name=="Route library") | .id' | head -1)
    [ -n "$run" ] && break; sleep 10
  done
  [ -z "$run" ] && { echo "FAILED $name: no run"; continue; }
  echo "run $run"
  fi
  while :; do
    st=$(gh api repos/$REPO/actions/runs/$run --jq '.status+" "+(.conclusion//"")')
    case "$st" in completed*) break;; esac; sleep 60
  done
  echo "result: $st"
  D=$S/batch_$name; rm -rf $D; mkdir -p $D
  art=$(gh api repos/$REPO/actions/runs/$run/artifacts --jq '.artifacts[0].id // empty')
  [ -z "$art" ] && { echo "FAILED $name run $run (no artifact)"; continue; }
  gh api repos/$REPO/actions/artifacts/$art/zip > $D/a.zip && (cd $D && unzip -q a.zip)
  if [ ! -f $D/generation-summary.json ]; then echo "FAILED $name run $run (no summary)"; continue; fi
  python3 -c "
import json,sys; d=json.load(open('$D/generation-summary.json'))
for r in d.get('results',[]): print('  ', r['centre'], r['vehicle'], r['status'], {k:r.get(k) for k in ('ready_for_review','needs_investigation','rejected','mapboxRequests','basemap') if k in r}, (r.get('detail') or '')[-160:].replace(chr(10),' '))
print('summary:', json.dumps({k: sum(1 for r in d['results'] if r['status']==k) for k in ('generated','failed','skipped_budget')}), 'used', d.get('used'))"
  if [ -d $D/route-library ]; then
    cp -r $D/route-library/. route-library/
    git add route-library
    git commit -q -m "Batch $name output from run $run [skip ci]

$(python3 -c "
import json; d=json.load(open('$D/generation-summary.json'))
for r in d.get('results',[]): print('-', r.get('library', r['centre']), r['status'], ', '.join(f'{k} {r[k]}' for k in ('ready_for_review','needs_investigation','rejected') if k in r))
print('Mapbox this month:', d.get('used'))")

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_011sitydSbr5HFAriF7UwwGT" && push && echo "committed $name"
  fi
  # No card on the Mapbox account may mean an unpublished usage cap: stop at the
  # first sign of Mapbox refusing requests, so the app's maps are never blocked.
  if python3 -c "import json,sys,re; d=json.load(open('$D/generation-summary.json')); sys.exit(0 if any(re.search(r'HTTP (401|402|403|429)', r.get('detail') or '') for r in d.get('results',[])) else 1)"; then
    echo "MAPBOX REFUSING REQUESTS after $name; stopping"; break
  fi
  if python3 -c "import json,sys; d=json.load(open('$D/generation-summary.json')); sys.exit(0 if any(r['status']=='skipped_budget' for r in d['results']) else 1)"; then
    echo "BUDGET REACHED after $name; stopping"; break
  fi
done
echo "=== ALL DONE $(date +%H:%M:%S)"
