# Lium CLI Command Reference

Written against `lium --version` **0.0.37**. Every flag below appears in that
binary's own `--help`; nothing here is extrapolated. When a newer CLI ships,
`lium <command> --help` is the authority, not this file.

## Table of Contents

- [Global Options](#global-options)
- [lium signup](#lium-signup)
- [lium init](#lium-init)
- [lium balance](#lium-balance)
- [lium ls](#lium-ls)
- [lium up](#lium-up)
- [lium ps](#lium-ps)
- [lium audit](#lium-audit)
- [lium describe](#lium-describe)
- [lium ssh](#lium-ssh)
- [lium exec](#lium-exec)
- [lium scp](#lium-scp)
- [lium rsync](#lium-rsync)
- [lium rm](#lium-rm)
- [lium logs](#lium-logs)
- [lium port-forward](#lium-port-forward)
- [lium reboot](#lium-reboot)
- [lium move](#lium-move)
- [lium update](#lium-update)
- [lium templates](#lium-templates)
- [lium volumes](#lium-volumes)
- [lium bk (backups)](#lium-bk-backups)
- [lium schedules](#lium-schedules)
- [lium ssh-keys](#lium-ssh-keys)
- [lium config](#lium-config)
- [lium theme](#lium-theme)
- [lium fund](#lium-fund)
- [lium topup](#lium-topup)
- [lium mine](#lium-mine)
- [lium provider](#lium-provider)
- [lium gpu-splitting](#lium-gpu-splitting)
- [lium whoami](#lium-whoami)
- [lium spend](#lium-spend)
- [lium billing](#lium-billing)
- [lium request](#lium-request)
- [lium cp](#lium-cp)
- [lium clusters](#lium-clusters)
- [lium completion](#lium-completion)
- [Batch Operations](#batch-operations)
- [Pod Targeting](#pod-targeting)
- [Environment Variables](#environment-variables)
- [Exit Codes](#exit-codes)

## Global Options

The root command takes exactly two options:

```
--version   Show the version and exit
--help      Show this message and exit
```

There is no `--config` and no `--debug` flag. Debug output is switched on with
the `LIUM_DEBUG=1` environment variable, and the config file location comes from
`lium config path`.

## lium signup

Create a Lium account and store the API key it mints. Fully non-interactive — this is
the command to use when the user has **no account yet**. Older CLI binaries do not have it —
probe with `lium signup --help` and update the CLI when it is missing.

```bash
lium signup [OPTIONS]
  --email EMAIL       The user's real email (REQUIRED) — the confirmation link goes there
  --name NAME         Display name (defaults to the email's local part)
  --password PASSWORD Account password (a strong one is generated when omitted)
  --json              Machine-readable output
```

The password can also come from the `LIUM_SIGNUP_PASSWORD` environment variable — `--password`
wins when both are set. Prefer the variable: a flag value is left behind in the shell history
and in `ps` output. Whatever its origin, the password is always reported back to the caller.

Ask the user for their **real** email — the account, its balance, password recovery and the
confirmation link are all tied to it. Never invent an address.

The command creates the account (`POST /users`), stores the minted API key in
`~/.lium/config.ini` under `api.api_key`, and sets up an SSH key. After it, `lium ls` and
`lium up` work with no further setup.

**Refuses to run when `api.api_key` is already configured** — it exits with an error instead
of creating a second, unreachable account. To sign up anyway, drop the existing key first:

```bash
lium config unset api.api_key   # then: lium signup --email ...
```

**Failures never strand the account.** When the command fails after the account was created —
the request timed out, or the API key could not be read back — the error still reports the
email and password, so the user can log in at https://lium.io and copy an API key from the
dashboard. With `--json`, that error goes to stderr as
`{"ok": false, "error": {...}, "data": {"email": "...", "password": "..."}}`.

Examples:
```bash
lium signup --email ada@example.com
lium signup --email ada@example.com --name Ada --json
LIUM_SIGNUP_PASSWORD=... lium signup --email ada@example.com
```

`--json` output:
```json
{
  "api_key": "sk_...",
  "email": "ada@example.com",
  "next_steps": ["...", "...", "..."],
  "password": "generated-or-supplied",
  "signup_credit_granted": true,
  "ssh_key_configured": true
}
```

- `password` — the dashboard login at https://lium.io. Hand it to the user; it is not stored anywhere else.
- `signup_credit_granted` — comes straight from the signup API response and is the authoritative
  answer to "did the $5 signup credit land?": `true` → granted; `false` → not granted (the
  once-per-IP gate, or the credit disabled platform-side); `null` → the backend did not report
  it (older backend) — read the balance instead: `lium balance --json`.
- Renting is not gated on email confirmation — a funded balance is the only requirement. Clicking
  the link in the **"Please confirm your email"** mail (the separate "Welcome to Celium!" mail
  carries no link) confirms the address, so that password resets and account emails reach the user.

## lium init

Initialize the CLI for a user who **already has an account** — `lium init` cannot create
one, use [`lium signup`](#lium-signup) for that. Plain `lium init` opens a browser and is
**not suitable for agent use**; the `--no-browser` / `--session` pair is the headless two-step.

```bash
lium init [OPTIONS]
  --no-browser    Print the auth URL + session ID instead of opening a browser (step 1)
  --session ID    Verify the auth session and save the API key (step 2)
```

For an agent that already holds an API key, write the config directly instead:
```bash
lium config set api.api_key YOUR_KEY
lium config set ssh.key_path ~/.ssh/id_ed25519
```

## lium balance

Show the current account balance.

```bash
lium balance [OPTIONS]
  --json   Print machine-readable JSON
```

## lium ls

List available GPU nodes. There is no positional argument — filter with `--gpu`.

```bash
lium ls [OPTIONS]
  --gpu TEXT              Filter by GPU type, e.g. A100
  --count INTEGER         Exact GPU count to match (e.g. 1, 8)
  --min-cuda FLOAT        Minimum CUDA version, e.g. 12.4
  --nvlink                Only nodes whose GPUs are all joined by NVLink (Link column NV#);
                          nodes with no topology report yet are excluded  (since 0.4.0)
  --min-download FLOAT    Minimum Download (Mbps) a node must report; nodes with no figure are
                          excluded; alias --min-ingress; 0, negatives, nan and inf exit 2 before
                          any request  (since 0.4.0)
  --lat FLOAT             Latitude for distance filtering
  --lon FLOAT             Longitude for distance filtering
  --max-distance INTEGER  Maximum distance in miles from --lat/--lon
  --sort FIELD            price_gpu | price_total | loc | id | gpu | download |
                          upload | price_per_gpu_hour | price_per_hour
                          (an explicit --sort wins over the ★ optimal ordering)
  --limit INTEGER         Limit the number of rows shown
  --format [table|json]   Output format; 'json' goes to stdout, suitable for jq
```

Examples:
```bash
lium ls                         # all nodes
lium ls --gpu H100              # only H100 nodes
lium ls --gpu H100 --count 8    # only 8×H100 nodes
lium ls --format json           # JSON output for parsing
lium ls --sort price_per_gpu_hour --limit 10
lium ls --gpu H200 --nvlink --min-download 2000   # NVLink boards with a Download floor — since 0.4.0
```

The table and JSON carry no interconnect field; `download_mbps` and `upload_mbps` are smoothed
averages of Lium's VerifyX check (a fetch of a real object), falling back to the
speed-test average, and neither is CDN throughput. Before a tensor-parallel or
weight-heavy job on a multi-GPU node, verify on the pod: `nvidia-smi topo -m` (all
off-diagonal GPU cells `NV#`), `nvidia-smi topo -p2p r` (all `OK`) and a timed download —
see "Before You Rent 8 GPUs" in SKILL.md.
`--format json` emits one object per node with these keys: `index`, `id`, `huid`,
`config` (e.g. `8×H200`), `gpu_type`, `gpu_count`, `price_per_gpu_hour`,
`price_per_hour`, `country`, `vram_gb`, `ram_gb`, `disk_gb`, `upload_mbps`,
`download_mbps`, `available_ports`, `docker_in_docker`, `is_pareto`,
`max_cuda_version`, `tier` (`secure` or `spot`), `available_gpu_count` (the free GPUs of a partly rented node). There is no `--country` or
`--max-price` filter on `ls`; filter the JSON (`jq`) or use the filters on
[`lium up`](#lium-up).

`/executors` is a public endpoint: `lium ls` succeeds with an invalid (revoked)
API key, so it proves nothing about authentication — use `lium balance` for that.
(With no key configured at all it exits 2 before any request; the commands that run
the interactive setup first — `up`, `ps`, `describe`, `logs`, `audit` — start the
browser auth flow instead.)

**Since 0.4.0 (lium#149):** the table gains **Link** (how the node's GPUs are wired, as
Lium saw with `nvidia-smi topo -m`: `NV18` = NVLink with 18 links, `PCIe/SYS` = PCIe only;
`—` until reported) after Config. A terminal narrower than about 120 columns hides it (the
footer says so); `--format json` always carries it. Download/Upload stay the speed-test figures;
there is no CDN column. `--format json` rows gain `link`, `nvlink`, `p2p` and `interconnect`
(counts and the GPU×GPU matrix), all `null` until Lium reports them. Both filters
are sent to the API and applied client-side too; when nothing is left the message is
`No available node reports NVLink between every GPU pair and Download ≥ 2000 Mbps`, followed by
each filter's rule. `lium describe` shows the same as Link / Topology rows, a Net row with the
speed-test figures, and `gpu.link`, `gpu.p2p`, `gpu.interconnect`, `machine.download_mbps` in
`--json`. On a CLI older than 0.4.0, verify on the pod (`nvidia-smi topo -m`, `nvidia-smi topo -p2p r`,
a timed download).

## lium up

Create a new pod. **Always pass `-y` for non-interactive (agent) usage.**

```bash
lium up [OPTIONS] [NODE_ID]
  NODE_ID                     Node UUID, HUID, or index from the last `lium ls`.
                              Optional — omit it and the filters below auto-select
                              the best node. (`lium up --help` prints NODE_ID without
                              brackets; the argument is optional all the same.)
                              Pass the UUID (`id` in `lium ls --format json`) on any
                              release before 0.3.0: there the HUID answers
                              "Node '<huid>' not found" although the help lists it.
                              Since 0.3.0 (lium#153) the HUID resolves too.
  -n, --name TEXT             Custom pod name
  -t, --template_id TEXT      Template ID
  -v, --volume TEXT           Volume spec: 'id:<HUID>' or 'new:name=<NAME>[,desc=<DESC>]'
  -y, --yes                   Skip the confirmation prompt (REQUIRED for agent use)
  --gpu TEXT                  Filter nodes by GPU type (e.g. H200, A6000)
  -c, --count INTEGER         Number of GPUs per pod
  --country TEXT              Filter nodes by ISO country code (e.g. US, FR)
  -p, --ports INTEGER         Minimum number of available ports required
  --ttl TEXT                  Auto-terminate after a duration (6h, 45m, 2d)
  --until TEXT                Auto-terminate at a local time ("today 23:00",
                              "tomorrow 01:00", "2025-10-20 15:30")
  --jupyter                   Install Jupyter Notebook (auto-selects a port)
  --no-ssh                    Create the pod and return instead of opening an SSH session
  --timeout SECONDS           Time budget for the whole command: finding the node,
                              renting it and waiting for the pod [default: 900]. Runs
                              out before the rent → exit 1, no pod. Runs out while the
                              pod is still starting → exit 1 with the pod named — it
                              keeps running and billing.
  --ready-timeout SECONDS     Bound only the wait for the pod to become ready (exit 1,
                              pod left running and named). Default: whatever
                              --timeout leaves.
  --verify-gpus               After the pod is ready, count the GPUs nvidia-smi sees
                              over SSH and compare with the billed count
  --strict-gpus               Remove the pod automatically when its GPU count does not
                              match what was requested or billed (a pod that could not
                              be checked over SSH is kept)
  --restore-backup TEXT       Backup ID to restore after the pod starts
  --restore-to TEXT           New or empty subdirectory for the startup restore
                              (required together with --restore-backup)
  --image TEXT                Docker image to run (e.g. pytorch/pytorch:2.0)
  --internal-ports TEXT       Internal ports to expose (comma-separated: 22,8000,8080)
  --dockerfile FILE           Build the pod image from this Dockerfile
                              (mutually exclusive with --image / --template_id)
  -e, --env TEXT              Environment variables (KEY=VALUE), repeatable
  --entrypoint TEXT           Container entrypoint
  --cmd TEXT                  Command to run in the container
  --ssh-name TEXT             Name to register a new SSH key under
                              (default: cli-<user>@<hostname>)
  --volume-encryption / --no-volume-encryption
                              Encrypt the local volume when supported (on by default)
```

`--no-ssh` matters for agents: without it `lium up` ends by opening an interactive
SSH session (or, with `--image`, by streaming container logs).

`lium up` has **no `--format json`**. With `--no-ssh` it prints the deploy
estimate, `renting <huid>…`, `pod <name> (id: <uuid>) created; waiting for it to
become ready` and `waiting for <huid>… <STATUS> (N s) · est. ready in ~M s (phase:
…)` progress lines on stdout, ends with one line of fixed shape,
`Pod <huid> (name: <name>, id: <uuid>) ready`, and exits 0. Read the pod record
afterwards with `lium ps <name> --format json` (or `lium describe <name> --json`).
Pass `--name` so that lookup is unambiguous.

`-c/--count` selects a node whose **total** GPU count equals N (`gpu_count` in
`lium ls`); free GPUs are not checked at selection time, so on a GPU-split host
with some GPUs already rented the rent takes what is free and the check below
catches the difference. Once the pod is running and `--ttl` is scheduled,
`lium up` **checks the GPU count itself, on every run**: the count the pod is
billed for (the `/pods` row's own count — what the SDK exposes as
`PodInfo.gpu_count`; no CLI JSON prints it in 0.0.37) against `--count` — or,
without `--count`, the node's free GPU count. With `--verify-gpus` it also runs
`nvidia-smi -L` over SSH and compares the visible count with the billed one. A
mismatch exits 1 with code `gpu_count_mismatch`; **without `--strict-gpus` the
pod stays running and billing** (the message names it — `lium rm` it), with
`--strict-gpus` the CLI removes it first. A pod that could not be checked over
SSH exits 1 with `gpu_verification_failed` and is kept either way.

Every exit 1 after "created" can leave a billing pod: `pod_not_ready` (the
`--timeout`/`--ready-timeout` budget ran out while the pod was starting — no TTL
was scheduled yet), `gpu_count_mismatch` without `--strict-gpus`,
`gpu_verification_failed`, `jupyter_install_failed`; `pod_start_failed` exits 3
and the pod may still be listed. So `lium up … || exit 1` is not enough for an
unattended run: on any non-zero exit run `lium ps <name> --format json` and
`lium rm <name> -y` when a pod exists (the skill's recipes do this).

`--ttl`/`--until` are applied **after** the pod is running (the termination is
scheduled through the API, `Lium.schedule_termination`; `lium schedules` lists it),
so a pod that failed on the way to `RUNNING`
has no TTL — check `lium ps` and `lium rm` it yourself.

Examples:
```bash
# Non-interactive (for agents):
lium up --gpu H100 -y --no-ssh                    # auto-select + default template
lium up --gpu H200 --country US --name train -y --no-ssh
lium up --gpu H100 --ttl 6h --jupyter -y --no-ssh

# Docker-run style (streams logs instead of SSH):
lium up --gpu A4000 --image pytorch/pytorch:2.0 -y
lium up --gpu H100 --image vllm/vllm-openai:latest -e HF_TOKEN=xxx -y

# Custom Dockerfile, built remotely:
lium up --gpu A4000 --dockerfile ./Dockerfile -y

# With volumes:
lium up --gpu H100 -v id:brave-fox-3a -y          # attach an existing volume
lium up --gpu H100 -v new:name=data -y            # create + attach a volume

# Specific node:
lium up 1 --name dev-pod -y                       # node #1 from the last ls
```

## lium ps

List active pods. The optional positional narrows the listing to one pod.

```bash
lium ps [OPTIONS] [POD_ID]
  POD_ID                 Show a single pod — name, HUID or UUID only, NOT an index
  --format [table|json]  Output format; 'json' goes to stdout, suitable for jq
```

`lium ps --format json` **is supported** and is the way an agent should read pod
state. There is no `-a/--all`, no `--sort`, no `--watch` and no `--json` alias
(`--json` is rejected with "No such option"). Each object carries: `index` (the
row number this shell's index targeting resolves against; `null` for a filtered
listing), `id`, `huid`, `name`, `status`, `gpu_type`, `gpu_count` (the **node's**
total GPU count, not the billed count on a GPU-split host), `config`,
`template`, `price_per_hour`, `spent_usd` (uptime × price, computed client-side),
`uptime`, `created_at`, `ip`, `ports` (map of internal → external port),
`ssh_cmd` (the API's `ssh root@<host> -p <port>`), `ssh_command` (a ready
`ssh -p <port> -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=<pin> root@<host>`
with the pod's host key pinned under `~/.lium/known_hosts/<pod id>` — add
`-i <key>` yourself), `removal_scheduled_at`, `jupyter_url`.

```bash
lium ps --format json | jq -r '.[] | "\(.name) \(.status) \(.gpu_count)x\(.gpu_type) $\(.price_per_hour)/h spent $\(.spent_usd)"'
lium ps my-pod --format json | jq -r '.[0].ssh_cmd'
```

A pod being deleted may show `DELETING` briefly; `FAILED`/`CREATION_FAILED` pods stay
visible for a few minutes.

## lium describe

Show everything known about one pod — ports, GPU, template, billing — as a
manifest. `POD_ID` is a pod name, HUID or UUID (**not** an index).

```bash
lium describe [OPTIONS] POD_ID
  --json   Print the manifest as machine-readable JSON
```

```bash
lium describe my-pod
lium describe my-pod --json | jq .
```

With `--json` the command never prompts for setup, so it is safe in scripts.

## lium audit

**Since lium 0.0.37.** Who did what to the account's pods, and
when: every rent, reboot, edit and delete with the session or API key that requested it;
entries the platform wrote by itself (a node reply, a balance stop) say `platform`.
An API key needs the read scope to read `GET /users/me/events`.

```bash
lium audit [OPTIONS]                 # since 0.0.37
  --pod TEXT             Only this pod: id, huid, name or index from the last ps; a deleted
                         pod's full id
  --since TEXT           Only events after this: 24h, 30m, 7d or an ISO timestamp (else exit 2)
  --key TEXT             Only actions made with this API key id
  --limit INTEGER        Newest events to fetch, 1–1000 (default 200; out of range exits 2 locally)
  --json                 Print the events as machine-readable JSON (newest first)
```

The table — When (UTC) / Pod / What / By — reads oldest first. `By` is `key <name> (<id8>)`,
`session` (browser) or `platform`. Exit `5` when `--pod` is neither a listed pod nor a full UUID
(a full id passes through so a deleted pod can be queried).

```bash
lium audit --since 24h                                              # today
lium audit --pod my-pod                                             # one pod's history
lium audit --json | jq '.[] | select(.actor.api_key_name == "ci")'  # one key's actions
```

## lium ssh

Open an interactive SSH session to a pod. It takes no options — to run a command
and exit, use [`lium exec`](#lium-exec).

```bash
lium ssh TARGET
  TARGET   Pod name/ID (eager-wolf-aa) or index from `lium ps` (1, 2, 3)
```

## lium exec

Execute commands on one or more pods. **This is the command an agent uses to run
things remotely** — it exits with the remote command's exit code, so
`lium exec <pod> "cmd" && next-step` behaves the way a caller expects.

```bash
lium exec [OPTIONS] TARGETS [COMMAND]
  TARGETS            Pod name/ID, index, comma-separated list, or "all"
  COMMAND            Command to execute (quote multi-word commands)
  -s, --script TEXT  Execute a local script file on the pod
  -e, --env TEXT     Set environment variables (KEY=VALUE)
  --max-output-bytes INTEGER  Fail once stdout and stderr together pass this many bytes (default 64 MiB)
  --json             Print machine-readable JSON (stdout, stderr, exit_code) instead of raw output
```

Examples:
```bash
lium exec my-pod "python train.py"
lium exec 1 "python --version"
lium exec 1 "nvidia-smi"
lium exec 1,2,3 "uptime"
lium exec all "df -h"
lium exec 1 --script setup.sh
lium exec 1 -e API_KEY=xyz "python app.py"
lium exec 1 --json "python train.py"
```

There is no `--timeout`, no `--detach` (added in 0.16.1) and no `--output`
in 0.0.37. `exec` waits
for the remote command **and every child that still holds its stdout/stderr**, so
a job started with a bare `&` keeps `exec` blocked. Detach it fully:

```bash
lium exec my-pod "mkdir -p /workspace/logs && nohup setsid bash -lc 'python train.py' > /workspace/logs/train.log 2>&1 < /dev/null & echo PID=\$!"
```

**Local stdin is not forwarded** — the remote command's stdin is closed at once,
so `lium exec my-pod "bash -s" < setup.sh` runs nothing. Use `--script setup.sh`
instead: the file's text is sent as the command (multi-line scripts are fine), and
its exit code comes back.

**Capturing output**: the human format prints an `Executing on <huid>` line on
stdout before the remote stdout, so `lium exec pod "echo \$!" > pid.txt` captures
both. Use `--json` and pick the field:

```bash
lium exec my-pod --json "nvidia-smi -L | wc -l" | jq -r '.results[0].stdout'
```

`--json` prints one object on stdout:
`{"ok": <all succeeded>, "results": [{"pod": "<huid>", "stdout": "...", "stderr": "...", "exit_code": N, "error": null}]}`
(one entry per target). On a failure before the command ran (no such pod, bad
script) it prints `{"ok": false, "error": {"code": ..., "message": ...}}` on
**stderr** and exits non-zero. The process exit code is the highest remote exit
code across targets.

## lium scp

Copy files between the local machine and pods. Upload is the default; `-d` flips
the direction.

```bash
lium scp [OPTIONS] TARGETS SOURCE_PATH [DESTINATION_PATH]
  TARGETS           Pod name/ID, index, comma-separated list, or "all"
  SOURCE_PATH       Local file (upload) or remote path (download)
  DESTINATION_PATH  Optional; for multiple pods a download destination must be a directory
  -d, --download    Download from the pods to the local machine
```

Examples:
```bash
lium scp 1 ./script.py                     # upload to ~/script.py on pod #1
lium scp eager-wolf-aa ./data.csv ~/data/  # upload into a directory
lium scp all ./config.json                 # upload to every pod
lium scp 2 /root/output.log ./outputs -d   # download from pod #2 into ./outputs/
```

*(0.17.0)* A download whose SOURCE_PATH is a remote directory is refused and leaves no
empty local file behind. There is no `-r/--recursive` and no `-p/--preserve`; use
[`lium rsync`](#lium-rsync) for directories.

## lium rsync

Sync a **local directory to pods** with rsync. It takes no options, and it only
goes one way: `LOCAL_PATH` must exist on your machine (the CLI rejects a path that
does not), so it cannot pull results back.

```bash
lium rsync TARGETS LOCAL_PATH [REMOTE_PATH]
  TARGETS      Pod name/ID, index, comma-separated list, or "all"
  LOCAL_PATH   Local directory to sync (must exist locally)
  REMOTE_PATH  Optional destination path on the pod
```

There is no `--bwlimit`, `--exclude`, `--delete` or download direction. To pull
results, or to tune the transfer, call `rsync` directly with the SSH details from
`lium ps --format json`: `ssh_command` is a ready `ssh -p <port> -o
StrictHostKeyChecking=accept-new -o UserKnownHostsFile=<pin> root@<host>` with the
pod's host key pinned under `~/.lium/known_hosts/<pod id>`; add your key
(`ssh.key_path` in `lium config show`; spell it `$HOME/…`, not `~/…` — `~`
inside `-e` is expanded by ssh from the passwd entry, not from `$HOME`) and drop
the trailing `root@<host>` for `-e` (rsync unquotes the `-o '…'` arguments
itself):

```bash
SSH_COMMAND=$(lium ps my-pod --format json | jq -r '.[0].ssh_command')
rsync -a --partial --inplace --progress --bwlimit=20000 \
  -e "${SSH_COMMAND% root@*} -i $HOME/.ssh/id_ed25519" \
  "${SSH_COMMAND##* }:/workspace/out/" ./out/
```

Do not add `-z` for media, checkpoints or other already-compressed data — it
only burns CPU. Pod → pod copies are covered in the skill's playbook.

## lium rm

Remove (terminate) pods. Removal is irreversible. The command exits non-zero when
nothing matched `TARGETS`, so a typo cannot look like a successful teardown.

```bash
lium rm [OPTIONS] [TARGETS]
  TARGETS    Pod name(s)/ID(s), index/indices, comma-separated list, or "all"
  -a, --all  Remove all active pods
  -y, --yes  Skip the confirmation prompt; required when stdin is not a terminal
  --in TEXT  Schedule the removal after a duration (e.g. 6h)
  --at TEXT  Schedule the removal at a time (e.g. "tomorrow 01:00")
  --rating INTEGER   Rate the pod's node 1-5 in the same call
  --feedback TEXT    Tell Lium how the node went (never blocks the removal)
```

`--in` and `--at` **schedule** a removal rather than filtering which pods to
remove; cancel a scheduled one with [`lium schedules rm`](#lium-schedules).

**Agent usage** — pass `-y` on every `rm`. Without a terminal on stdin (or with
`LIUM_NONINTERACTIVE=1`) and without `-y`, the command names the pods it would
have removed and the command to re-run, exits 2 (`confirmation_required`) and
removes or schedules nothing; a piped `yes` is not approval (up to lium 0.0.41 a piped `lium rm my-pod` removed the pod).
```bash
lium rm my-pod -y           # single pod
lium rm -a -y               # all pods
lium rm 1,2,3 -y            # several by index
lium rm my-pod --in 6h -y   # schedule removal in six hours
```

## lium logs

Stream logs from a pod.

```bash
lium logs [OPTIONS] POD_ID
  POD_ID              Pod name, HUID or UUID — NOT an index
  -n, --tail INTEGER  Number of lines to show from the end of the logs
  -f, --follow        Follow log output
```

Examples:
```bash
lium logs abc123           # last 100 lines
lium logs abc123 -n 50     # last 50 lines
lium logs abc123 -f -n 10  # follow, with 10 lines of history
```

## lium port-forward

Forward a local port to a pod's internal port. Useful for Jupyter, TensorBoard and
other web services.

```bash
lium port-forward [OPTIONS] TARGET PORT
  TARGET                    Pod name/ID or index
  PORT                      The internal port on the pod to forward to
  -l, --local-port INTEGER  Local port to bind (defaults to the same as PORT)
```

Examples:
```bash
lium port-forward my-pod 8888     # localhost:8888 -> pod's 8888
lium port-forward 1 8000 -l 3000  # localhost:3000 -> pod's 8000
```

## lium reboot

Reboot pods.

```bash
lium reboot [OPTIONS] [TARGETS]
  TARGETS           Pod name(s)/ID(s), index/indices, or "all"
  -a, --all         Reboot all active pods
  --volume-id TEXT  Volume ID to attach when rebooting
```

A reboot ends the processes and can delete files on the pod. Keep a copy of what you can't lose outside Lium.

## lium move

Move a pod whose machine is down to another machine (CLI v0.62.0 or later).

```bash
lium move [OPTIONS] TARGET
  TARGET      Pod name/ID or index (one pod)
  --to NODE   Node ID or HUID, one of the 10 cheapest free ones. Default: the cheapest
  -y, --yes   Skip the prompt and accept the machine's price
  --empty     With --yes: move a pod that has no backup. Its files are lost
  --json      Print the new pod as JSON
```

Works while the machine or its container runtime is down, after a failed reboot, and for a pod stopped for low balance (top up first); otherwise it is refused. A cluster pod can't be moved.
It rents a machine with the same GPUs, **deletes the old pod** and only starts the restore of the latest backup, into the folder `restored` of the new pod's volume. The new pod or the restore can still fail after that.

Before `--yes`, tell the user all of this and ask, and always ask before `--empty`:
- Only files that are in that backup can come back (the command below shows its folder). Lium's automatic backups leave out credentials and caches, such as `.env`, `.ssh`, `.aws` and `.cache`. Every other file on the old pod is lost, and so is anything written after that backup. An attached volume moves with the pod.
- The new hourly price. `--yes` accepts the price at the moment of the move, so have the user accept that it may be higher than the one shown. If they don't, let them run the command themselves without `--yes`: it shows the current price and asks. A rise of more than $0.01 per GPU-hour after that stops the move; a smaller rise can still be charged.
- A Reserved pod's term ends with the move and its deposit may be lost.

```bash
set -o pipefail
printf 'X-API-Key: %s' "$LIUM_API_KEY" \
  | curl -fsS "https://lium.io/api/pods/$POD_ID/move-targets" -H @- \
  | jq '{backup_path, backup_completed_at, targets: [.targets[] | {executor_id, hourly_price}]}'
```

It needs `LIUM_API_KEY` exported: `curl` doesn't read the CLI's config file. The first target is the cheapest; with `--to`, take that node's price.

`backup_completed_at` null: no backup that this move can restore. Before `--empty`, list the pod's completed backups (`lium bk logs` shows only the newest 10 entries, failed ones too):

```bash
set -o pipefail
printf 'X-API-Key: %s' "$LIUM_API_KEY" \
  | curl -fsS "https://lium.io/api/backup-logs/pod/$POD_ID?limit=100&page=1" -H @- \
  | jq '{has_next, completed: [.items[] | select(.status == "COMPLETED" and .deletion_state == null) | {id, completed_at, expired_at}]}'
```

While `has_next` is true, read the next `page`. A backup listed here, for example of a folder outside the volume, is not restored by the move. Tell the user about each one and its ID, and go on only if they still want to. If the command for any page exits with an error or prints nothing, say that you couldn't check, and don't use `--empty`.

`backup_path` null, or the call fails: say that you don't know which folder was backed up.
Don't take it from `lium bk show`: that is the current schedule, which may have changed since the backup.
The move restores the latest backup at that moment, which can be a newer one of another folder. So promise no file, and have the user accept that every file on the old pod may be lost.

Pass the pod's full `id` from `lium ps --format json` as TARGET and write it down: a row number can point at another pod after the next `lium ps`, and the new pod takes the old one's name.
Stop if another pod in that list has this `id` as its `name`: the CLI could pick that one. Create or rename no pod until the move is sent.

Report files as recovered only when `lium bk restore-logs NEW_POD_ID` shows the restore as `COMPLETED` with an empty Error column, and the files the user needs are in the `restored` folder (ask which ones, then look with `lium exec`). `COMPLETED` with an error means that files can be missing: tell the user the error.

Pass `--json` to `lium move`, so that a failure carries its code. If it fails with anything but `Nothing was moved` or the three refusals below, **remove neither pod and don't repeat the move**, even if the message or hint says to (for example `this pod's delete is still running. Press Move again…`): the old pod may hold the only copy of the files. This covers timeouts, `rent_outcome_unknown` and every other `409` or `5xx`. Show the user the message and what `lium ps` lists, and contact Lium support with the original pod ID.

Three refusals also moved nothing, without saying so: `price_changed`, `backup_gone` and `Insufficient balance`. Tell the user why, and move again only if they approve, with the new price or backup in front of them.

Code `no_move_target`: nothing moved. Either no free machine has these GPUs, or the `--to` node isn't among the 10 cheapest free ones (leave `--to` out).

## lium update

Update the configuration of a running pod.

```bash
lium update [OPTIONS] TARGET
  TARGET             Pod name/ID or index
  --jupyter INTEGER  Install Jupyter Notebook on the given internal port
```

## lium templates

List available Docker templates and images. It takes no options.

```bash
lium templates [SEARCH]
  SEARCH   Text search to filter templates (e.g. "pytorch", "tensorflow")
```

**Notes**:
- The table shows Name / Image / Tag / Type / Status — **no template id**. Since 0.0.39
  (lium#217) `lium templates --format json` (alias `--json`) prints the ids; on 0.0.37/0.0.38, to get
  an id for `lium up -t`, read the API directly (the same key the CLI uses):
  ```bash
  curl -s https://lium.io/api/templates -H "X-API-Key: $LIUM_API_KEY" \
    | jq -r '.[] | "\(.id)  \(.docker_image):\(.docker_image_tag)  \(.name)"'
  ```
  or use the Python SDK (`Lium().templates("pytorch")` returns objects with `.id`).
- Without `--template_id`, `lium up` uses the node's default **PyTorch (CUDA)**
  template — fastest to start. Several `daturaai/pytorch` tags exist (e.g.
  `...-cuda12.8-...` and `...-cuda13.0...`); pick a CUDA 12.8+/13.0 tag for
  Blackwell GPUs (B200/B300, RTX PRO 6000, RTX 5090).
- Default Docker-in-Docker (dind) image: `daturaai/dind`
- `/templates` is a public endpoint — the command succeeds even with a bad API key.

## lium volumes

Manage persistent volumes.

```bash
lium volumes list                     # list all volumes
lium volumes new NAME [-d DESC]       # create a volume (-d, --desc)
lium volumes rm INDICES [-y, --yes]   # remove by index from the last `lium volumes list`
```

`volumes rm` takes **indices from the previous listing**, not names or HUIDs — run
`lium volumes list` first.

## lium bk (backups)

Manage pod backup configurations. `POD_ID` is a pod name/ID or an index from
`lium ps`.

```bash
lium bk show POD_ID                   # show the backup config
lium bk set POD_ID [OPTIONS]          # set or update it
  --path TEXT    Explicit path inside the pod volume to back up (REQUIRED)
  --every TEXT   Backup frequency (1h, 6h, 24h)
  --keep TEXT    Retention period (1d, 7d, 30d)
  -y, --yes      Skip the confirmation prompt
lium bk now POD_ID [OPTIONS]          # trigger an immediate backup (no prompt, no -y)
  -n, --name TEXT         Backup name (e.g. 'pre-release')
  -d, --description TEXT  Backup description
lium bk logs [POD_ID] [--id ID]       # backup logs, or details of one backup
lium bk cancel --id ID [-y]           # cancel an active backup, keep its history
lium bk delete --id ID [-y]           # delete the stored data of a completed backup
lium bk restore POD_ID --id ID        # restore a backup (--id is required)
  --to TEXT      New or empty restore subdirectory
                 (default: <pod volume>/restored, e.g. /workspace/restored)
  -y, --yes      Skip the confirmation prompt
lium bk restore-logs [POD_ID] [--id ID]
lium bk restore-cancel --id ID [-y]   # cancel an active restore
lium bk rm POD_ID [-y]                # remove the backup config
```

`--path` on `bk set` is a required flag, not a positional, and there is no
default: `lium bk set 1 --path /workspace/checkpoints --every 6h --keep 7d`.
Back up a stable subdirectory rather than the whole volume. A backup can also be
restored into a brand-new pod at creation time with
`lium up ... --restore-backup ID --restore-to /workspace/restored`.

## lium schedules

Manage scheduled pod terminations (the ones created by `lium rm --in/--at` and by
`lium up --ttl/--until`).

```bash
lium schedules list       # list all pods with scheduled terminations
lium schedules rm INDICES # cancel by index from the listing
```

## lium ssh-keys

Manage the SSH public keys registered with Lium.

```bash
lium ssh-keys list   # list the keys registered with Lium
lium ssh-keys sync   # register every local SSH pubkey that isn't on Lium yet
```

## lium config

Manage the CLI configuration (`~/.lium/config.ini`).

```bash
lium config show                          # display the entire configuration
lium config get api.api_key               # get one value
lium config set ssh.key_path ~/.ssh/key   # set one value (interactive without VALUE)
lium config unset api.api_key             # remove one value
lium config path                          # print the config file path
lium config reset [--confirm]             # reset to defaults
lium config edit                          # open in the default editor
```

## lium theme

Set the CLI color theme. The argument is required and accepts only two values.

```bash
lium theme {dark|light}
```

## lium fund

Fund the account with TAO — or with free alpha stake — from your
wallet. **Always pass `-y` for agent use.**

```bash
lium fund [OPTIONS]
  -w, --wallet TEXT  Name of the local wallet to fund from
  -a, --amount TEXT  Amount to fund with (TAO; USD when --alpha)
  --alpha            Fund with free alpha stake
  -k, --hotkey TEXT  Origin hotkey the alpha is staked under — SS58 address or
                     wallet hotkey name (required with --alpha)
  --json             Print machine-readable JSON
  -y, --yes          Skip confirmation prompts
```

Examples:
```bash
lium fund -w default -a 1.5 -y
lium fund --alpha -k <hotkey-ss58> -a 25 -y --json   # -a is USD when --alpha
```

## lium topup

Top up the balance with a stablecoin.

```bash
lium topup currencies [OPTIONS]         # list supported stablecoins and networks
  --refresh            Bypass the cache and re-fetch
  --json               Print machine-readable JSON
lium topup create [OPTIONS]             # create an invoice, print the deposit address
  -a, --amount FLOAT   Top-up amount in USD (required)
  -c, --currency TEXT  Stablecoin code, e.g. USDT (required)
  -n, --network TEXT   Network, e.g. tron (required)
  --json               Print machine-readable JSON
```

Send exactly the returned `crypto_amount` to the deposit address on that network;
the balance is credited once the transfer confirms.

```bash
lium topup create -a 20 -c USDT -n tron --json
```

## lium mine

Bootstrap a **provider** machine: clone `Datura-ai/lium-io` into
`compute-subnet`, install the executor tooling, write `neurons/executor/.env` and
start the executor container. It runs on the GPU host you are contributing, not
on a renter's laptop.

`lium provider --help` calls this "renter workflows" — that blurb is wrong; the
code clones and starts a provider executor.

```bash
lium mine [OPTIONS]
  -k, --hotkey TEXT  Miner hotkey SS58 address
  -d, --dir TEXT     Target directory
  -b, --branch TEXT  Branch to install from
  -a, --auto         Run without prompting
  -v, --verbose      Show the plan banner
```

With `--register TOKEN` (the command the portal's Add Node page shows) it also adds the
node to your account and waits until it is listed; `lium mine --help` lists `--price`,
`--gpu-type`, `--wait` and `--portal-url` for that path. *(0.17.0)* `--ip` registers the
node at a given public IPv4 (CGNAT, or a port-forwarding VPS), `--internal-port` sets the
port the service listens on (default 8080) and `--external-port` the port validators
connect to (default: the internal one). A service or SSH port another process holds now
fails before `docker compose up`, naming that process.

## lium provider

Provider-side commands — a different persona from `lium mine`.
Hotkey registration on SN51 itself is done with `btcli subnet register`, not here.

```bash
lium provider [OPTIONS] COMMAND [ARGS]...
  -w, --coldkey TEXT  Bittensor coldkey (wallet) name; falls back to
                      LIUM_PROVIDER_COLDKEY, then `provider.coldkey` in the config
  -k, --hotkey TEXT   Hotkey name on that coldkey; falls back to
                      LIUM_PROVIDER_HOTKEY, then `provider.hotkey`
  --portal-url TEXT   Override the lium-miner-portal base URL
  --json              Machine-readable JSON (one envelope per command)
  --debug             Error context on stderr; verbose logging
  -y, --yes           Auto-confirm the persona gate for spend-affecting subcommands
  --dry-run           Skip irreversible subprocess calls (e.g. ssh), report intent only
```

Sub-commands: `billing`, `config`, `machine`, `machine-request`, `node`, `portal`,
`status`, `sync`. Run `lium provider <sub> --help` for their flags.
`lium provider node address NODE_ID IP_ADDRESS PORT` moves a node to a new IP and port and keeps its id and history.

## lium gpu-splitting

Prepare Docker storage on a host for LIUM GPU splitting.

```bash
lium gpu-splitting check [--device PATH]        # inspect the host, print the plan, change nothing
lium gpu-splitting setup [--device PATH] --yes  # end-to-end Docker storage setup
lium gpu-splitting verify                       # verify the host meets the requirements
```

`setup` is the only one that changes the host, and it stops on an interactive
confirmation of the plan — pass `--yes` from a script.

## lium whoami

Show the API key in use (fingerprint and source), the account, balance, SSH key and CLI version.
The first thing to run when a command answers 401 or acts on the wrong account.

```bash
lium whoami
lium whoami --json | jq .account_id
```

## lium spend

Hourly burn, estimated spend per active pod, and the runway the balance leaves. Spent is
price × wall time since each pod was created (a PENDING pod is $0); it is an estimate, not the
billed amount — `lium billing history` is the ledger.

```bash
lium spend
lium spend --format json | jq '.burn_per_hour, .runway_hours'
```

## lium billing

The account's charges as the ledger recorded them.

```bash
lium billing history                  # every pod charged, removed ones included
```

## lium request

Ask providers for a GPU type that is sold out. The providers who list that GPU type are told,
and the request shows on https://lium.io/machine-requests.

```bash
lium request B300 -n 8     # -n/--count: GPUs wanted on one node
lium request H200 --json
```

## lium cp

Copy files between two pods directly over SSH: the data goes pod to pod, not through this
machine. A one-off key is placed for the copy and removed afterwards. Both pods need `rsync`.
POD is a name, HUID, id or index from `lium ps`; a trailing `/` on a source directory copies its
contents, as in rsync.

```bash
lium cp dev-pod:/workspace/src train-pod:/workspace/
lium cp 1:/workspace/ckpt/ 2:/workspace/ckpt/ --exclude '*.tmp' --bwlimit 50000
#  --bwlimit KIB_PER_S  --exclude PATTERN (repeatable)  --delete  --json
```

## lium clusters

Multi-node clusters on one InfiniBand/RoCE fabric: rent N whole nodes of one fabric as a single
all-or-nothing cluster. Every member runs the cluster template, shares the pod name and gets a
private overlay address (10.42.0.<rank+1>); node 0 is the master.

```bash
lium clusters                         # fabrics with free nodes (same as 'clusters list')
lium clusters --format json           # for scripts and agents
lium clusters up 1 --nodes 2 -n job   # rent 2 nodes of fabric #1 as one cluster
lium clusters ps                      # your clusters
lium clusters show job --hostfile     # members, overlay IPs, mpirun hostfile
lium clusters rm job -y               # remove every member
```

## lium quote

Quote a job on a node before you rent it: compute, volume and backup at the rates billing charges.
NODE is a row number from the last `lium ls`, a node HUID or a UUID. Nothing is reserved, and no
API key is needed. Egress is billed at what AWS charges, so the quote has no amount for it.

```bash
lium quote 1 --hours 2
lium quote cosmic-hawk-f2 --hours 24 --gpus 1 --volume-gb 200 --format json
#  --hours (required)  --gpus (default: the node's free GPUs, as `lium up` rents)  --volume-gb  --backup-gb
```

## lium job

`lium job run` rents a pod, runs one command within a budget and a deadline, copies the outputs back
and removes the pod. The removal is scheduled on the server at the earlier limit right after the
rent, so it holds when this process exits. A crash during the rent can still leave a pod without
it: check `lium ps`. The budget is approximate: charges can go past it.
Outputs are copied back after a failure or a timeout too.

```bash
lium job run "python train.py" --gpu H100 --budget 5 --deadline 1h \
    --input train.py:/root/train.py --output /root/model.pt:model.pt
lium job run "nvidia-smi" --gpu H100 --budget 1 --deadline 10m --format json | jq .status
#  --gpu and --budget (USD) and --deadline (seconds, 30m, 2h) are required; --count  --env KEY=VALUE
#  --max-price-per-gpu-hour  --input/--output are repeatable
```

Exit codes: 0 success, the command's own code when it failed, 124 when the budget or the deadline
stopped it, 1 otherwise. **An output file over 10 GiB is not copied back, and the exit code is still
0:** the pod is removed with it. Look for `not copied` in the output (`missing_outputs` in `--format json`), and send big results to
your own storage from inside the command.

## lium record

Show what a pod ran on and what it cost, to repeat or cite the run: the GPU, the image (with its
digest when the template pins one), the node's driver, CUDA and interconnect, start and end, why
it ended, and what the ledger charged. A pod UUID works after the pod is removed; a running pod
also takes its name, HUID or `lium ps` row.

```bash
lium record 1
lium record 3f2b9c1e-8a4d-4b6e-9f10-2c3d4e5f6a7b --format json | jq .launch_snapshot
```

## lium reset-gpu

Reset a pod's hung GPUs without a new pod. It stops every process in the pod (also when you name
one GPU), resets the GPUs and starts the pod again. Files stay.

```bash
lium reset-gpu my-pod
lium reset-gpu my-pod --gpu 0 --gpu 2      # GPU index as nvidia-smi shows it in the pod
lium reset-gpu my-pod --yes --json         # --yes is required when stdin is not a terminal
```

## lium gpu-clocks

Lock a pod's GPU core clock to a range in MHz, or put it back to the driver default. Nothing in
the pod is stopped.

```bash
lium gpu-clocks my-pod --lock 1400,1800
lium gpu-clocks my-pod --lock 1400,1800 --gpu 0 --gpu 1
lium gpu-clocks my-pod --reset --json
```

## lium transfer

Send USD from your balance to another account, by e-mail or account id. The API key needs the
`billing` scope. It asks first; `--yes` skips the question, and `--json` needs `--yes`.

```bash
lium transfer friend@example.com 25
lium transfer 3f1c...-uuid 10 --note "GPU hours" --yes --json
```

Errors exit non-zero with the API's code: `self_transfer`, `insufficient_balance`,
`recipient_unavailable`. **Exit 6 (`transfer_outcome_unknown`) means the answer was lost and the
transfer may have happened.** Do not run it again. Check the transfer history on the Billing page,
and if it is not there, contact support with the idempotency key the command printed.

## lium mcp

Serve Lium as a local MCP server over stdio, with the tools `list_gpus`, `rent_pod`, `list_pods`,
`run_command`, `remove_pod` and `get_balance`. It uses the API key `lium init` saved, or
`LIUM_API_KEY`. It needs the `mcp` extra: `pip install -U "lium.io[mcp]"`.

```json
{"mcpServers": {"lium": {"command": "lium", "args": ["mcp"]}}}
```

## lium completion

Print the shell line that enables tab completion, or install it.

```bash
lium completion zsh            # print the line for zsh
lium completion --install      # append it to the current shell's rc file
```

## Batch Operations

`exec`, `scp`, `rsync`, `rm` and `reboot` take several targets at once, as a
comma-separated list or `all`:

```bash
lium exec 1,2,3 "apt update"
lium exec all "nvidia-smi"
lium scp all ./requirements.txt
lium rsync all ./project
lium rm 1,2,3 -y
```

## Pod Targeting

The pod argument is called `TARGET` (single) or `TARGETS` (several) in the CLI's
own help; `logs`, `ps` and the `bk` sub-commands call it `POD_ID`. What each
form accepts is **not** uniform:

| Form | Example | Accepted by |
|------|---------|-------------|
| Name / HUID / UUID | `lium ssh eager-wolf-aa` | every command |
| Index from the last `lium ps` | `lium ssh 1` | `ssh`, `exec`, `scp`, `rsync`, `rm`, `reboot`, `move`, `update`, `port-forward`, `bk *`, `audit --pod` (since 0.0.37) — **not** `ps`, `describe` or `logs` |
| Comma list | `lium exec 1,2,3 "cmd"` | `TARGETS` commands only |
| All | `lium exec all "cmd"` | `TARGETS` commands only |

`lium ps 1`, `lium describe 1` and `lium logs 1` match the literal string `1`
against pod names and IDs; they do not resolve indices, so they report the pod as
not found unless a pod is actually named `1`.

An index is resolved against the last `lium ps` **run in this shell** (the CLI
keeps that snapshot for 10 minutes) and refused with exit 2 / `stale_pod_index`
(a configuration error: "Pod index 1 cannot be used before 'lium ps' has shown
the list in this shell") when there is no snapshot, it is older than 10 minutes,
or the pod that row showed is gone. Prefer names: read them once with `lium ps --format json` and
pass those.

## Environment Variables

```bash
LIUM_API_KEY=xyz lium ls                    # override the API key
LIUM_DEBUG=1 lium up --gpu H100 -y          # debug output
LIUM_BASE_URL=https://staging.lium.io/api lium signup --email ada@example.com
LIUM_SIGNUP_PASSWORD=pw lium signup --email ada@example.com  # keeps the password off argv
LIUM_PROVIDER_COLDKEY=... LIUM_PROVIDER_HOTKEY=... lium provider status
```

`LIUM_BASE_URL` (default `https://lium.io/api`, the `/api` suffix included) points the SDK
**and** `lium signup` at another backend — use it to sign up against staging.
`LIUM_PAY_URL` overrides the payments backend the same way.

There is no `LIUM_SSH_KEY` variable — the SSH key path lives in the config
(`lium config set ssh.key_path ...`).

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | General error |
| 2 | Configuration error (bad arguments, unreadable script, missing config, no API key) |
| 3 | API error — the API refused or failed the call: 401 (bad or revoked key), 404, 429, 5xx |
| 4 | SSH error |
| 5 | Pod not found |
| 6 | Permission denied — the API answered 403 (an empty balance on `lium up`, for one) |

Since **0.0.31** (lium#104) every command runs under one error handler
(`handle_errors` in `lium/cli/utils.py`), so the table holds for all of them:
`lium ps` with a revoked key exits `3`; `lium up` with an empty balance exits `6`.
`lium ls` reads the public node list and succeeds with any key, so it is not a key check.
Inside a batch the rule changes: `rm`, `reboot`, `scp`, `rsync` (and `volumes rm`,
`schedules rm`) finish the batch and exit `1` naming the items that failed, whatever
the API answered for them (`Failed to remove pods: brave-orbit-b9`); only their
target lookup before the batch exits `3`/`6`. The exceptions are `lium provider …`,
which keeps its own map (`1` arguments, `2` auth, `3` portal, `5` ssh, `6` config
missing, `7` token-cache contention), and `lium gpu-splitting …`, which runs on the
host without the API and exits `1` on any failure. `lium exec` exits with the remote
command's code (`5` when no pod matched, `2` on a bad argument or unreadable
script). Under `--json` (`exec`, `describe`, `balance`,
`fund`, `topup`, `signup`) a failure is one JSON object on stderr,
`{"ok": false, "error": {"code": ..., "message": ...}}`, and stdout stays empty;
`--format json` (`ls`, `ps`) reports a failure as text.

`lium audit` *(since 0.0.37)* adds nothing to the table: its 401 is
exit `3` like every other command's, with the hint that if the key works for
`lium ps` the backend does not yet open `/users/me/events` to API keys.
