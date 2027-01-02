---
name: lium
description: Agent-first compute — GPU pod management on Lium platform via CLI and Python SDK. Use for creating a Lium account, renting GPUs, creating/managing pods, deploying ML workloads (LLM serving, diffusion, RL, batch jobs), transferring files to and from remote GPUs, running long jobs in the background, checking GPU utilisation and cost, verifying the GPU count of a rented pod, and programmatic compute management. Triggers on "lium", "lium.io", "lium-sdk", "create a lium account", "sign up for lium", "sign up without an email", "fingerprint", "fingerprint signup", "lium api key", "GPU rental", "rent a GPU", "GPU pod", "cloud GPU", "remote GPU", "deploy to GPU", "run on 8 GPUs", "vllm on lium", "nvidia-smi on the pod", "pull results from the pod", any lium CLI command (lium up/ls/ps/describe/ssh/exec/scp/rsync/rm/fund/audit), lium SDK, @machine decorator.
allowed-tools: Bash(lium:*), Bash(curl:*)
---

# Lium CLI & SDK

Lium — agent-first compute: a GPU rental platform. Pods are Docker containers with root SSH access and direct GPU passthrough.

- **GitHub**: https://github.com/Datura-ai/lium
- **PyPI**: https://pypi.org/project/lium.io/
- **Docs**: https://docs.lium.io
- **Dashboard**: https://lium.io

> **Covers the latest released lium CLI and SDK.** Install or upgrade to it before you start: `pip install -U lium.io` (or `uv tool upgrade lium.io`). A mark such as *(0.16.1)* says the feature is in that release; an older CLI can lack it.

## Quick Install

Standalone binary — no Python or dependencies required:

```bash
curl -fsSL https://raw.githubusercontent.com/Datura-ai/lium/main/scripts/install.sh | bash
```

This auto-detects OS (Linux/macOS) and architecture, downloads the binary to `~/.lium/bin/lium`, and adds it to PATH.

After install, authentication depends on whether the user has a Lium account:

- **No account, and no mailbox you can read** → **fingerprint signup**: one call to `POST /auth/signup`, no email, no password, no confirmation link. This is the fully autonomous path — see "No Account Yet — Sign Up".
- **No account, but a human is there to click a confirmation link** → `lium signup --email <their email>` — same section. Do not send the user to the web signup form.
- **Has an account** → `lium init` (opens a browser) or `lium init --no-browser` for headless/agent use — see "Authentication Setup for Agents".

```bash
curl -fsS -X POST https://lium.io/api/auth/signup \
  -H 'Content-Type: application/json' -d '{}'    # no account, no mailbox
lium signup --email ada@example.com              # no account, human can confirm
lium init                                        # existing account, browser
lium init --no-browser                           # existing account, headless
```

Verify setup:

```bash
lium balance   # prints a balance -> auth works; prints an error -> it does not
```

### Alternative Install (via pip/uv)

```bash
# Via uv (isolated env)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install lium.io

# Via pip
pip install lium.io
```

## Fastest Path: Zero to a Running Pod (measured)

An agent with nothing gets an account, a funded balance and a pod with SSH ready in one script. The
only step that can need a person is the payment itself (a card form, a 3-D Secure check, or a wallet
send). Copy-paste, with `jq` and the CLI installed:

```bash
set -euo pipefail
API=https://lium.io/api
umask 077                                                       # the files below hold credentials
mkdir -p -m 700 ~/.ssh && { [ -f ~/.ssh/id_ed25519 ] || ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/id_ed25519; }  # lium up needs an SSH key
# 1. Account + rent key, no e-mail (0.3 s). The fingerprint is the only login: keep it.
[ -s account.json ] || curl -fsS -X POST $API/auth/signup -H 'Content-Type: application/json' -d '{}' > account.json
LIUM_API_KEY=$(jq -er .api_key account.json)                    # fails if the key was not minted (it can be null)
export LIUM_API_KEY
# 2. A key that can only pay (session login 0.4 s + mint 0.4 s). It reaches no pods.
TOKEN=$(curl -fsS -X POST $API/auth/login -H 'Content-Type: application/json' \
  -d "{\"fingerprint\":\"$(jq -r .fingerprint account.json)\"}" | jq -er .token)
bkey=$(curl -fsS -X POST $API/keys -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"agent-billing","scopes":["billing"]}' | jq -er .key)
# 3a. Card: a Stripe page for a person to pay (0.5 s; nothing is charged until they pay)
curl -fsS -X POST $API/stripe/create-checkout-session -H "X-API-KEY: $bkey" -H 'Content-Type: application/json' \
  -d '{"amount":10,"success_url":"https://lium.io/billing?success=true","cancel_url":"https://lium.io/billing"}' | jq -r .url
# 3b. Or crypto: an invoice to pay from a wallet (1.3 s)
# curl -fsS -X POST $API/tmc-pay/create-invoice -H "X-API-KEY: $bkey" -H 'Content-Type: application/json' \
#   -d '{"amount":10,"crypto_currency":"USDC","crypto_network":"base"}' | jq '{deposit_address,crypto_amount}'
# 4. Wait for the credit (card: about 2 s after the payment)
for i in $(seq 450); do                                           # up to 15 min
  [ "$(curl -fsS $API/users/me -H "X-API-KEY: $LIUM_API_KEY" | jq '.balance > 0')" = true ] && break; sleep 2
done
[ "$(curl -fsS $API/users/me -H "X-API-KEY: $LIUM_API_KEY" | jq '.balance > 0')" = true ]   # stops here if not credited
# 5. Rent the cheapest matching node; returns when SSH answers (about 22-26 s on a cached image)
POD=$(lium up --gpu RTX4090 --ttl 30m --yes --json | jq -r .pod.huid)
lium exec "$POD" --json "nvidia-smi -L"
```

Measured on lium.io, 26 Sep 2026, from a cloud VM:

| Step | Seconds | Needs a person? |
|---|---:|---|
| Account + API key, no e-mail (`POST /auth/signup`) | 0.3 | no |
| Account + API key + SSH key, with e-mail (`lium signup --email`) | 1.3 | no; the verification link does not gate renting |
| Session login + billing-only key | 0.9 | no |
| Steps 1–3a above as one script: nothing → payment link | 1.5 | no |
| Card payment page (Stripe Checkout) | 0.5–0.9 | the payer enters a card |
| Card payment → balance credited (webhook, median) | 2.0 | — |
| Crypto invoice | 1.3–1.4 | the payer sends from a wallet |
| `lium ls --format json` | 0.6 | no |
| `lium up … --json` → SSH ready, cached image | 22–26 | no |
| `lium up` → SSH ready, image not cached on the node (median) | ~55 | no |

Everything except the payment and the pod start takes about 3 s. Renting needs a balance above 15
minutes of the node's price; a $0 balance is refused in about 3 s with `insufficient_balance` (exit 6).
Card top-up straight from a saved card through the API (`lium topup card`) is not switched on yet.

## Agent-Specific: Non-Interactive Usage

**CRITICAL**: Many lium commands are interactive by default. As an agent, always pass all parameters explicitly to avoid interactive prompts.

### No Account Yet — Sign Up

`lium init` authenticates a user who **already has an account**. To create one, ask a single
question — **can anyone read the mailbox?** No: fingerprint signup, one call, fully autonomous.
Yes: `lium signup --email <their real email>`.

Only create an account when the user asks for one. Never invent an email address and never use a
disposable inbox to fake the email path — when there is no mailbox, sign up with a fingerprint.

#### Fingerprint Signup — No Email, Fully Autonomous

A **fingerprint** here is a 32-character random string Lium mints as the account credential — not
a passkey, not WebAuthn, not biometrics, not a device fingerprint. Nothing is scanned. One HTTP
call completes the signup, so "I cannot sign up without a human" is wrong.

```bash
# empty body — Lium names the account itself (lium_a1b2c3)
curl -fsS -X POST https://lium.io/api/auth/signup \
  -H 'Content-Type: application/json' -d '{}'
# {"user_id":"...","username":"lium_a1b2c3","fingerprint":"<32 chars>",
#  "api_key":"sk_...","signup_credit_granted":true|false}

# when api_key is a string, store it and continue — no confirmation step in between
lium config set api.api_key sk_...
lium ls
```

- `api_key` can be `null` — minting it is allowed to fail without failing the signup. When it is
  `null`, stop before configuring the CLI: sign in with the fingerprint and mint a key on the
  dashboard.
- `fingerprint` is the **dashboard login** at https://lium.io/login and the **only** recovery path
  — Lium stores just a hash. It is returned **exactly once** and nobody, support included, can
  look it up. Hand it to the user for their password manager, and treat it like a password:
  never paste it into a pod, a log, a commit or a ticket. Workloads use the API key instead.
- `signup_credit_granted` says whether the credit landed — do not promise $5 before reading it.
  It is `false` when the platform has the credit off, and when this IP already signed up once.

Send `{}`. The optional `username` is a display name only — it is not part of the login, the
web form never asks for one, and requesting a taken name fails with `409`. Rate limit per IP:
5/min, 20/day. There is no CLI flag yet — `lium signup` is the email path only. Full walkthrough:
https://docs.lium.io/pod-users/fingerprint-signup

#### Email Signup — `lium signup`

When a human can confirm the address, `lium signup` does the whole cold start — no browser, no
dashboard, no web form:

```bash
lium signup --email ada@example.com   # creates the account, stores the API key
lium ls                               # browse machines
lium up <node-id> -y                  # rent
lium ssh <pod>                        # connect
```

Ask for their **real email** first — the account, its balance and password recovery are tied to
it, and the confirmation link is sent there.

`lium signup` prints the generated password — hand it to the user, it is their dashboard login
(to choose one instead, pass `--password` or set `LIUM_SIGNUP_PASSWORD`, which keeps it off argv).
Even when the command fails after the account was created — a timeout, or the API key could not
be read back — the error still reports the email and password, so the account is never stranded.
Add `--json` for a machine-readable
`{email, password, api_key, signup_credit_granted, ssh_key_configured, next_steps}`.
The key is written to `~/.lium/config.ini`, so the account is then indistinguishable from one
set up with `lium init`.

Older binaries do not have the command. Probe for it, and update when it is missing:

```bash
lium --version                        # diagnostics only — probe the command itself below
lium signup --help >/dev/null 2>&1 || echo "CLI too old — update it"

# Binary install (installed via install.sh): auto-updates on launch, or force it
curl -fsSL https://lium.io/install.sh | bash

# pip / uv install
uv tool upgrade lium.io    # or: pip install -U lium.io
```

On an older CLI that cannot be updated, the same signup is three HTTP calls:

```bash
BASE=https://lium.io/api

# No mailbox to confirm? Use the fingerprint signup above instead of steps 1-3.

# 1. Create the account. An API key named "Default" is minted server-side here; current
#    backends return it in the response — {"msg": "success", "api_key": "sk_...",
#    "signup_credit_granted": true|false} — older ones mint it without returning it.
curl -sX POST $BASE/users -H 'Content-Type: application/json' \
  -d '{"name":"Ada","email":"ada@example.com","password":"..."}'

# 2-3. Only when the response had no api_key: log in for a JWT, read the key back (format sk_...).
TOKEN=$(curl -sX POST $BASE/users/login -H 'Content-Type: application/json' \
  -d '{"email":"ada@example.com","password":"..."}' | jq -r .token)
KEY=$(curl -s $BASE/keys -H "Authorization: Bearer $TOKEN" \
  | jq -r '.[] | select(.name=="Default") | .key')

lium config set api.api_key "$KEY"
# leave ssh.key_path unset — the CLI generates and configures the key on first use,
# and setting the path to a key that does not exist yet makes it skip that
```

### Before the First Rental — Balance

`lium up` calls `POST /executors/{executor_id}/rent`, and the balance is the only gate: a fresh
account can rent as soon as it is funded, email confirmed or not. Map the error to the action:

| 403 on rent | Meaning | Action |
|---|---|---|
| `"Insufficient balance"` | The account balance is zero. | Fund the account — see "Funding options" below. |

#### Email confirmation

Confirming the address does not gate renting. It confirms the address itself, so that password
resets and account emails reach the user. Registration sends **two** mails: `"Welcome to Celium!"`
(no link in it) and `"Please confirm your email"` — only the second one carries the link. Point
the user at that subject, and ask them to click the link. That is the normal path.

Two endpoints on `https://lium.io/api` cover the cases where it does not work. Neither needs
auth; both take JSON:

```bash
# Mail never arrived / link expired (tokens are valid 24h) — send a fresh one
curl -sX POST https://lium.io/api/auth/resend-verify-email \
  -H 'Content-Type: application/json' -d '{"email":"ada@example.com"}'
# 400 "User doesn't exist." or "Email is already verified." when it does not apply

# User pastes the link instead of clicking it — finish verification from its ?token=
curl -sX POST https://lium.io/api/auth/verify-email \
  -H 'Content-Type: application/json' -d '{"token":"<token from the link>"}'
```

#### The $5 signup credit

The signup credit is $5 when the platform has it enabled **and** no other account has signed up
from this IP address — nothing about the email domain matters. Do not explain a `403 "Insufficient
balance"` with the credit: that error only says the balance is zero, and the answer to it is to
fund the account.

Whether it landed is answered by `signup_credit_granted` in the signup response (also in
`lium signup --json`): `true` → granted, `false` → not granted. When it is `null` or absent —
the backend does not report it — read the balance:

```bash
lium balance --json   # {"balance_usd": 5.0}
```

#### Funding options

- Dashboard: https://lium.io/billing
- Headless invoice: `POST /tmc-pay/create-invoice` with header `X-API-Key: sk_...` and a body of
  `{"amount": <USD>, "crypto_currency": "...", "crypto_network": "..."}` (all three required).
  Valid currency/network pairs come from `GET /tmc-pay/currencies` (same API key header). The
  response carries `deposit_address`, `crypto_amount`, `hosted_invoice_url` and `expires_at` —
  give these to the user to pay from their wallet, do not move funds on their behalf.

  ```bash
  # {"currencies": [{"code": "USDT", "network": "tron", ...}, ...]} — pick a pair from here
  curl -s https://lium.io/api/tmc-pay/currencies -H "X-API-Key: sk_..."

  curl -sX POST https://lium.io/api/tmc-pay/create-invoice -H "X-API-Key: sk_..." \
    -H 'Content-Type: application/json' \
    -d '{"amount": 20, "crypto_currency": "USDT", "crypto_network": "tron"}'
  ```

- `lium fund -w default -a 10.0 -y` for users with a TAO wallet — here `-a` is an amount of
  **TAO**, not dollars. `-a` means USD only on the `--alpha` path, which moves alpha the
  user already has staked: `lium fund --alpha -k <hotkey-ss58> -a 10 -y`.

SSH keys need no extra registration — the public key at `ssh.key_path` is registered
server-side right before renting.

### Authentication Setup for Agents

For a user who already has an account (skip if you just ran the signup flow above and stored the key).

**Preferred: two-step headless auth** — no API key needed, no blocking, no browser:

1. Run `lium init --no-browser` — get auth URL and session ID (exits immediately)
2. Show the URL to the user, ask them to open it and click Approve
3. Wait for user to confirm they approved
4. Run `lium init --session <SESSION_ID>` — saves API key + sets up SSH

```bash
lium init --no-browser
# [i] Open this URL to authenticate:
#     https://lium.io/cli/approve/xJinnT3Vt6...
# [i] Then complete authentication with:
#     lium init --session abc123def456

# ... user confirms they approved ...

lium init --session abc123def456
# [✓] API key saved
```

**Fallback options** (if `--no-browser` is unavailable or user already has an API key):

```bash
# Option 1: Direct config
lium config set api.api_key YOUR_API_KEY
lium config set ssh.key_path ~/.ssh/id_ed25519

# Option 2: Environment variable (session only)
export LIUM_API_KEY=YOUR_API_KEY
```

For fallback options, the user must get an API key from https://lium.io Account Settings.

### Verify Setup

```bash
lium balance       # prints a balance -> auth works; an error -> it does not
```

Do not run `lium config show` (or `lium config get api.api_key`) to check the setup: both
print the API key in full, and anything an agent prints ends up in its transcript and logs.
`lium balance` proves the key works without ever showing it. If you must confirm where the key
is stored, check that `~/.lium/config.ini` exists.

### Non-Interactive Pod Creation

Always use `-y` flag and pass all parameters. Add `--no-ssh` too: without it a
successful `lium up` ends by opening an interactive SSH session, which stalls an
agent (`--image` mode streams container logs instead).

```bash
# WRONG (interactive):
lium up              # one confirmation prompt before renting
lium up 1            # same — the prompt is the acquire confirmation

# RIGHT (non-interactive):
lium up --gpu H100 -y --no-ssh                        # auto-selects node + default template
lium up --gpu A100 -c 2 --country US -y --no-ssh      # with filters
lium up --gpu H100 --name my-pod --ttl 6h -y --no-ssh # with name and auto-termination
lium up --gpu A6000 --image pytorch/pytorch:2.0 -y    # custom docker image (streams logs)
lium up --gpu H100 --jupyter -y --no-ssh              # with Jupyter
lium up --gpu H100 -c 8 --name train --ttl 6h --verify-gpus --strict-gpus -y --no-ssh
                                                      # checks billed + nvidia-smi GPU counts; removes the pod on a mismatch
```

Rent by spec, not by id: `lium up --gpu <type> [-c N] [--country CC]` (and, since 0.0.39 (lium#209), `Lium.rent(gpu_type=, gpu_count=, min_cpus=, min_vram_gb=, max_price_per_gpu_hour=, …)` in the SDK) **picks a matching node and rents it in one call**. The backend route that picks the cheapest is live (`GET /version` lists `rent_by_spec`); since 0.0.39 (lium#209) `lium up --gpu` and `Lium.rent` use it; 0.0.37/0.0.38 do not call it and pick locally (the first Pareto-optimal row of `ls()`, not the cheapest). Do not `lium ls` first and rent the first row yourself: it is neither the cheapest nor guaranteed still free. On a 0.0.37/0.0.38 SDK, which has no `rent()`, `ls()` + `up(executor_id=)` is the only path — pick by `price_per_hour`, not the first row (example in `references/sdk-reference.md`).

`lium up` exits 0 only when the pod is running (and, with `--verify-gpus`, when
the GPU counts agree). It exits 1 **with the pod still running and billing** when
its `--timeout` (default 900 s) runs out while the pod is starting
(`pod_not_ready`) or when the GPU count is wrong and `--strict-gpus` was not
given (`gpu_count_mismatch`). After any non-zero exit: `lium ps <name> --format
json`, and `lium rm <name> -y` if a pod is listed.

### Before You Rent 8 GPUs — Check Interconnect and Ingress First

A multi-GPU listing does not tell you how the GPUs are wired together or how fast the
node pulls from the internet. Both decide whether a tensor-parallel / FSDP job runs at
all and how long the weights take to arrive. Check them in the first minute of the
rental, before any download or launch, and delete the pod if they are wrong.

```bash
lium exec <pod> "nvidia-smi topo -m; nvidia-smi topo -p2p r"
```

Read `topo -m`: every off-diagonal GPU cell must be `NV#` (e.g. `NV18` on H100/H200,
`NV12` on A100) for a proper HGX board. `PIX`/`PXB`/`PHB`/`NODE`/`SYS` means PCIe — several
times slower for NCCL collectives. Read `topo -p2p r`: every off-diagonal cell must be
`OK`; `NS` everywhere means peer-to-peer is disabled (seen on virtualised 8× H200 hosts),
and NCCL fails on its first all-reduce with `unhandled cuda error` / `operation not
supported`.

Decision rule for TP/FSDP jobs: all `NV#` and all `OK` → proceed. Anything else →
`lium rm <pod> -y` and pick another node. If the job must run there anyway, NCCL only works
over loopback sockets, and TP=8 serving of a large model is impractical. Each `lium exec` is
a fresh SSH session, so a bare `export` in one call is gone in the next; pass the variables
with `-e` on the call that runs the job:

```bash
lium exec <pod> -e NCCL_P2P_DISABLE=1 -e NCCL_SHM_DISABLE=1 -e NCCL_IB_DISABLE=1 -e NCCL_SOCKET_IFNAME=lo "python train.py"   # virtualised host without RDMA NICs
```

One independent process per GPU (batch inference, best-of-N generation, sweeps) does not
need the interconnect and runs at full speed on any eight cards.

Ingress: the **Download (Mbps)** column in `lium ls` is a smoothed average of Lium's
VerifyX check, which fetches a real object of known size and hash (the speed-test average is
the fallback when VerifyX has no figure; **Upload** follows the same order). It flags nodes under
100 Mbps as slow; it does not predict Hugging Face or PyPI throughput. The same
756 GB checkpoint pulled at 2.6–4 GB/s, 1.04 GB/s and 45–200 MB/s on three nodes listed in
the same few-hundred-Mbps band. Measure before committing:

```bash
lium exec <pod> "curl -o /dev/null -sS -w '%{http_code} %{speed_download}\n' 'https://speed.cloudflare.com/__down?bytes=50000000'"   # HTTP code, bytes/s (>= 100 MB is refused with 403)
lium exec <pod> "curl -L -o /dev/null -sS --max-time 20 -w '%{http_code} %{speed_download}\n' https://huggingface.co/openai-community/gpt2/resolve/main/model.safetensors"   # same for the Hugging Face CDN; -L follows the redirect, 20 s cap, nothing written to disk
```

Do the arithmetic: bytes to download ÷ measured bytes/s. At 45 MB/s a 750 GB checkpoint is
4.6 h of idle GPU billing; at 1 GB/s it is 12.5 min. Uplink varies as much (30 KB/s vs
0.5 MB/s seen) — push results from the pod to Hugging Face / S3 directly rather than through
the controlling machine. The listing carries an NVLink verdict, and `lium ls` / `lium describe` show interconnect and
ingress with a **Link** column; `--nvlink` filters for it. On an older CLI without the **Link**
column, these commands are the check.

### Non-Interactive Funding

```bash
# WRONG (interactive):
lium fund

# RIGHT:
lium fund -w default -a 10.0 -y   # fund 10 TAO, skip confirmation
```

User must have a verified TAO wallet at https://lium.io/billing.

No TAO? Two paths that need no browser on your side *(0.16.1)*:

```bash
lium topup create -a 20 -c USDT -n tron --json     # stablecoin: send exactly crypto_amount to deposit_address
lium topup link -a 10 --wait 900 --json            # card: hand the printed Stripe Checkout url to a person; waits for the credit
lium topup wait --above 0 --timeout 900 --json     # resume waiting (exit 3 credit_not_seen on time-out)
```

`topup link` needs a key with the `billing` scope (`LIUM_BILLING_API_KEY`, or
`lium signup --billing-key`).

### Agent Gotchas / Known Pitfalls

#### After Install — Export PATH

```bash
export PATH="$HOME/.lium/bin:$PATH"  # needed in current shell session
```

#### After `lium init --session` — Verify with `lium balance`

After completing the two-step auth, run `lium balance` to verify: a balance means the key
works; an error with exit `3` means it does not. `lium ls` returns results with any key
(the node list is public), so it proves nothing about the key.

#### Exit Codes Hold Since 0.0.31 — Still Read the Output

Since lium **0.0.31** every command exits non-zero when it fails (table in
`references/cli-commands.md` § Exit Codes): `lium ps` with a revoked key exits `3`,
a 403 exits `6`, and `lium ssh no-such-pod-xyz` exits `5`:

```bash
lium ssh no-such-pod-xyz              # prints "No active pods" (or "Pod '…' not found"), exits 5
lium rm pod-a,pod-b -y                # one refused by the API: "Removed 1 pod(s): pod-a" / "Failed to remove pods: pod-b", exits 1
```

Two things `$?` alone does not tell you: a batch (`rm`, `reboot`, `scp`, `rsync`)
finishes the batch and exits `1` naming the items that failed — read the line to
learn which — and an empty result is a success (`lium ls --format json` prints `[]`
and exits `0` when no node matches). Prefer the machine-readable modes
(`lium ls --format json`, `lium ps --format json`, `lium exec --json`) and check the
result there: `--json` commands put a failure on stderr as one JSON object,
`{"ok": false, "error": {...}}`, with stdout empty; `--format json` prints
`Error: ...` as text. Releases before 0.0.31 printed `Error: ...` and exited `0` on
most failures; pin `lium>=0.0.31` when a script branches on `$?`.

#### Pod Targeting — Prefer Names

Use the pod **name** (e.g. `lunar-lion-4c`) from `lium ps` output for targeting — not a numeric index. An index is resolved against the last `lium ps` **in this shell** and refused with `stale_pod_index` when that listing is missing, older than 10 minutes, or no longer shows that pod.

#### `-y` Exists on the Destructive Commands

`lium rm`, `lium up`, `lium move`, `lium fund`, `lium volumes rm`, `lium bk set/rm/restore` all
take `-y, --yes`. A piped `yes` is not approval — always pass `-y`:

```bash
lium rm my-pod -y      # non-interactive
lium rm -a -y          # remove all pods non-interactively
lium rm my-pod         # without a terminal: names the pod, exits 2, removes nothing
```

#### Templates

- Without `--template_id` or `--image`, `lium up` uses default **PyTorch (CUDA)** template — fastest to start
- Default Docker-in-Docker (dind) template image: `daturaai/dind`
- Search templates: `lium templates pytorch` (text search; the table has **no id
  column**; since 0.0.39 (lium#217) `lium templates --format json` / `--json` prints the ids)
- To get a template id: `curl -s https://lium.io/api/templates -H "X-API-Key: $LIUM_API_KEY" | jq -r '.[] | "\(.id) \(.docker_image):\(.docker_image_tag)"'`
  or `python -c "from lium.sdk import Lium; [print(t.id, t.docker_image, t.docker_image_tag) for t in Lium().templates('pytorch')]"`
- To use specific template: `lium up --gpu H100 -t <TEMPLATE_ID> -y`
- To use custom Docker image: `lium up --gpu H100 --image pytorch/pytorch:2.0 -y`

#### Which Key Am I Using — `lium whoami`

`lium whoami` *(0.16.1)* prints the API key in use (fingerprint and where it came from:
`LIUM_API_KEY` or `~/.lium/config.ini`), the account, the balance, the SSH key and the CLI
version — run it first when a command answers 401, or acts on the wrong account
(`lium whoami --json | jq .account_id`). On older CLIs there is no renter-side `whoami`
(`lium provider portal whoami` is the *provider* portal session); there, run `lium balance`:
it prints a balance when the key works and, since 0.0.31, exits `3` when the key is bad or
revoked. Do **not** use `lium ls` for this: the node list is public, so it succeeds with any key.

#### Long-Running Commands Over SSH

`lium exec` runs the command in the foreground and returns only when **every
process still holding its stdout/stderr** has exited — a job started with a bare
`&` keeps `exec` blocked, and a long-running `exec` can also stall when the SSH
session drops. Detach anything that runs longer than a minute (installs, model
downloads, training, servers), then poll a log file:

```bash
# Start detached: new session (setsid), immune to hangup (nohup), stdin closed, output to a file.
# (\$! is escaped for the local shell; the remote prints the background PID.)
lium exec my-pod "mkdir -p /workspace/logs && nohup setsid bash -lc 'pip install vllm' > /workspace/logs/install.log 2>&1 < /dev/null & echo PID=\$!"

# Poll — do not `tail -f` through exec, it never returns
lium exec my-pod "tail -n 20 /workspace/logs/install.log"
lium exec my-pod "kill -0 <PID> && echo running || echo finished"
```

`lium logs my-pod --follow` streams the container's PID 1 output only — it does
not show processes you started via `exec` unless they write to `/proc/1/fd/1`.
`lium exec my-pod --detach "python train.py"` *(0.16.1)* does this for you and prints the PID and log path.

#### Stopping a Remote Job — Never `pkill -f` From a One-Liner

Inside `lium exec` (and any `ssh host bash -c '…'` one-liner) the whole command
is the invoking shell's own command line, so `pkill -f "python train.py"` matches
that shell too and kills the session before or instead of the job — the call
returns a broken pipe and the job may still be running (two agents lost sessions
this way on the same day). Stop jobs by PID: write one when you start (`… & echo \$! > /tmp/job.pid` —
escaped, like every `$` inside a double-quoted `lium exec "…"`, or the local shell expands it to nothing and the
pod gets an empty PID file) and stop with `kill \$(cat /tmp/job.pid)` as below. If you must search by name, list first and
exclude your own shell and its parent, then kill the PIDs you inspected:

```bash
lium exec my-pod "kill \$(cat /tmp/job.pid)"                                    # preferred
lium exec my-pod "pgrep -f 'python train.py' | grep -vx -e \$\$ -e \$PPID"      # inspect, then kill <pid>
```

#### PEP 668 on Default PyTorch Template

The default `daturaai/pytorch` image is based on Ubuntu 24.04 where system `pip` is PEP 668 protected (`externally-managed-environment`). Use one of:

```bash
# Option 1: venv on the fast volume (recommended — keeps torch from the image via --system-site-packages)
python3 -m venv --system-site-packages /workspace/venv && . /workspace/venv/bin/activate && pip install <pkg>

# Option 2: uv (fast; a venv under /workspace, or --system)
curl -LsSf https://astral.sh/uv/install.sh | sh && export PATH="$HOME/.local/bin:$PATH"
uv venv /workspace/venv --system-site-packages && uv pip install --python /workspace/venv/bin/python <pkg>

# Option 3: allow system-wide install (one-off)
pip install --break-system-packages <pkg>      # or: export PIP_BREAK_SYSTEM_PACKAGES=1
```

#### Missing System Tools in Base Image

The default GPU base image does not include `ffmpeg`, `rsync`, `nvcc` (the CUDA
compiler), `tesseract`, `jq`, `htop`, `tmux`, `screen`, `libnuma1`, `git-lfs`.
`apt-get` works as root; install what the job needs first:

```bash
lium exec my-pod "apt-get update -qq && apt-get install -y -qq ffmpeg rsync jq tmux git-lfs libnuma1"
```

`rsync` must be present **on the pod** for a plain `rsync` or the SDK's `Lium.rsync()`
to work; the CLI's `lium rsync` installs it first (`apt-get install -y rsync` when
`which rsync` fails on the pod). Compiling CUDA extensions (FlashAttention, custom kernels) needs
`nvcc`: check `which nvcc`, and prefer prebuilt wheels or a `-devel` image tag.

Note: `libnuma1` is required by `sglang`'s `sgl_kernel` and some `vllm` configs — missing it causes cryptic "kernel not found" errors that actually mean the `.so` failed to load.

#### Cold-Start Expectations

Don't assume a pod is broken if it's quiet for several minutes after launch. Typical timings:

- Pod provisioning + SSH ready: ~30-60s
- Docker image pull: usually cached, ~0-30s
- Package installs (`pip install vllm`): ~2-5 min
- Model download from HuggingFace (4B-class): ~1-2 min; (70B+): ~5-10 min
- vLLM engine init (4B model, single GPU): ~2-3 min
- sglang + 70B+ sharded (CUDA graph capture of ~50 graphs): **15-25 min**

Use `lium logs my-pod --follow` to watch progress, or poll a log file from `lium exec`.

#### Verify HuggingFace Model Exists Before Deploy

Before spinning up a pod for a specific model (e.g. `vllm serve <repo>`), confirm the `repo_id` exists on HuggingFace — typos like `qwen3.5-4b` (doesn't exist) vs `Qwen/Qwen3-4B` waste a full cold-start cycle.

```bash
curl -s "https://huggingface.co/api/models?search=qwen+2.5+7b&limit=10" | jq -r '.[].id'
```

#### Pod Vanishes from `lium ps`

Pods with internal status `DELETING` are filtered out of `lium ps`. `FAILED` pods remain visible (with `FAILED` status) — so if a pod was `RUNNING` and fully disappears, it's being deleted, not failing. To investigate:

- Check the dashboard (https://lium.io) — it shows full history including deleted pods
- Grab logs before the pod vanishes: `lium logs <name>` (while it still exists)
- Known issue: the CLI does not currently surface a deletion reason. If reproducible, report to the platform team.

#### Pod Creation Failures — 3-Minute Visibility Window

When `lium up` fails during provisioning, the pod is kept in status `CREATION_FAILED` for ~3 minutes before being auto-cleaned up (with a 10-min safety net if the cleanup task is delayed). During this window:

- `lium ps` will show the pod with status `CREATION_FAILED`
- `lium logs <name>` may have partial output from the failed creation
- After ~3 minutes the pod disappears — if your agent polled later, it will see no trace

For reliable failure diagnosis, poll `lium ps` every ~10-30s for the first few minutes after `lium up`, or check both `RUNNING` and terminal failure states explicitly.

#### "Executor Not Found" on `lium up <id>`

If an executor is visible on the lium.io dashboard but `lium up <node-id>` or `lium ls` doesn't show it, the platform's availability filter rejected it. Reasons include: low free disk space, high disk utilization, unresponsive health checks, or missing verification. **`lium ls` is the source of truth for rentable machines** — prefer filtering/selecting from `lium ls` output rather than matching IDs from the website.

## Agent Playbook

The loop that works unattended, from a shell with `LIUM_API_KEY` set. Every pod
gets a **name** (so it can be found again), a **TTL** (so a crashed agent does
not bill for days) and a **GPU-count check** (so you do not pay for GPUs that are
not there). Work runs **detached** and is polled; results are pulled with
`rsync`; the run ends with `rm` and a `ps` that shows nothing left.

```bash
export LIUM_API_KEY=sk_...           # non-interactive auth; beats ~/.lium/config.ini
NAME=job-$(date +%s)

# 1. Pick hardware from JSON, not from the table, and keep the node's id (the UUID) for step 2.
#    Pick from ls yourself only when you need a filter `up --gpu` lacks (here: tier and a price sort).
#    Otherwise rent by spec (`lium up --gpu H200 -c 8`, see Non-Interactive Pod Creation): since 0.0.39 the backend
#    picks the cheapest node; 0.0.37/0.0.38 pick the first Pareto row locally. A node you pick here may be
#    taken by step 2 — the `||` cleanup there covers that.
NODE=$(lium ls --gpu H200 --count 8 --format json | jq -c 'map(select(.tier=="secure")) | sort_by(.price_per_gpu_hour) | .[0]')
[ "$NODE" != null ] || { echo "no secure-tier 8×H200 node is listed"; exit 1; }
jq -r '"\(.huid) \(.config) $\(.price_per_hour)/h \(.country)"' <<<"$NODE"
NODE_ID=$(jq -r '.id' <<<"$NODE")

# 2. Rent that node, non-interactively, with a TTL; --no-ssh returns as soon as the pod is RUNNING.
#    A node id takes no --gpu/-c (a node id and the filters exclude each other); with no --count the
#    rent takes the node's free GPUs — the 8 that step 1 filtered on — and --verify-gpus --strict-gpus
#    removes the pod when the GPU count it sees is not that.
#    The pod bills from the moment the rent is accepted: when up fails later (pod_not_ready
#    after --timeout, an SSH check that could not run), the pod is still there — remove it.
lium up "$NODE_ID" --name "$NAME" --ttl 6h -y --no-ssh --verify-gpus --strict-gpus \
  || { lium ps "$NAME" --format json >/dev/null 2>&1 && lium rm "$NAME" -y; exit 1; }

# 3. Read the pod record (up prints no JSON) and keep the evidence of what you pay for.
#    ps's gpu_count is the node's GPU count (= the billed count for a whole-node rent like this one;
#    `lium up --verify-gpus` above already compared the pod row's own billed count)
lium ps "$NAME" --format json > pod.json
BILLED=$(jq -r '.[0].gpu_count' pod.json)
SEEN=$(lium exec "$NAME" --json "nvidia-smi -L" | jq -r '.results[0].stdout' | grep -c '^GPU ' || true)
[ "$SEEN" = "8" ] && [ "$BILLED" = "8" ] || { echo "GPU count mismatch: asked 8, billed $BILLED, visible $SEEN"; lium rm "$NAME" -y; exit 1; }

# 4. Prepare the pod (fast path, tools, venv) — one --script exec; stdin is NOT forwarded
cat > setup.sh <<'EOF'
set -e
mkdir -p /workspace/{logs,out,hf}
apt-get update -qq && apt-get install -y -qq rsync ffmpeg jq >/dev/null
python3 -m venv --system-site-packages /workspace/venv
. /workspace/venv/bin/activate && pip install -q "huggingface_hub[hf_transfer]"
EOF
lium exec "$NAME" --script setup.sh

# 5. Start the job detached (capture the PID from --json), then poll. The wrapper writes train.py's exit
#    code to /workspace/logs/exit_code when it ends, so step 6 can tell a finished job from a crashed one.
lium scp "$NAME" ./train.py /workspace/train.py
#    `cd …;` not `cd … &&`: `&` after an and-list backgrounds the whole list in a subshell that keeps the
#    SSH session's stdout, and `lium exec` would then wait for the job instead of returning the PID.
PID=$(lium exec "$NAME" --json "cd /workspace; HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=1 nohup setsid bash -c '/workspace/venv/bin/python train.py > /workspace/logs/train.log 2>&1; echo \$? > /workspace/logs/exit_code' > /dev/null 2>&1 < /dev/null & echo \$!" | jq -r '.results[0].stdout' | tr -d '[:space:]')
# The remote always exits 0 here, so a failed `lium exec` is lium's own error: exit 5 = the pod is gone
# (TTL fired, removed elsewhere), anything else an API/SSH hiccup to retry — never "job finished". An empty
# PID does not mean the job did not start: the command may have reached the pod before the hiccup, so look
# before you remove anything.
[ -n "$PID" ] || { echo "no PID came back; check the pod before retrying:"; lium exec "$NAME" "pgrep -af '[p]ython train.py'; tail -n 20 /workspace/logs/train.log"; exit 1; }
while :; do
  OUT=$(lium exec "$NAME" --json "kill -0 $PID 2>/dev/null && echo running || echo finished"); rc=$?   # lium's own exit, before any pipe
  [ "$rc" -eq 5 ] && { echo "pod gone (TTL or removal)"; exit 1; }
  if [ "$rc" -eq 0 ]; then
    STATE=$(jq -r '.results[0].stdout' <<<"$OUT" | tr -d '[:space:]')
    [ "$STATE" = finished ] && break
    lium exec "$NAME" "tail -n 2 /workspace/logs/train.log"
  fi
  sleep 60
done

# 6. Pull results and logs (no -z for binary output; resumable); tear down only when both the pull and the
#    job succeeded. A failed rsync or a non-zero exit code keeps the pod, and the pod keeps billing until
#    you `lium rm` it yourself, so look at logs/train.log and decide.
EXIT_CODE=$(lium exec "$NAME" --json "cat /workspace/logs/exit_code" | jq -r '.results[0].stdout' | tr -d '[:space:]')
SSH_COMMAND=$(lium ps "$NAME" --format json | jq -r '.[0].ssh_command')   # read it again: a restart can move host or port; ssh -p <port> <pinned host-key options> root@<host>
rsync -a --partial --inplace --progress -e "${SSH_COMMAND% root@*} -i $HOME/.ssh/id_ed25519" \
  "${SSH_COMMAND##* }:/workspace/out/" ./out/ || { echo "rsync failed; pod kept for a retry"; exit 1; }
rsync -a --partial --inplace --progress -e "${SSH_COMMAND% root@*} -i $HOME/.ssh/id_ed25519" \
  "${SSH_COMMAND##* }:/workspace/logs/" ./logs/ || { echo "rsync of logs failed; pod kept for a retry"; exit 1; }
[ "$EXIT_CODE" = 0 ] || { echo "train.py exited with $EXIT_CODE (see logs/train.log); pod kept, still billing"; exit 1; }
lium rm "$NAME" -y
lium ps --format json | jq 'length'   # 0 → nothing left billing
```

`lium exec <pod> --script setup.sh` is the safe way to run a multi-line setup: no
quoting games, and the script's exit code comes back. (`lium exec <pod> "bash -s"
< setup.sh` does **not** work — local stdin is never forwarded.) Capture remote
output with `--json | jq -r '.results[0].stdout'`; the human format prints an
`Executing on …` line on stdout first. The `stdout` field keeps its trailing
newline: strip it (`tr -d '[:space:]'`, or `grep -c` as above) before comparing
it or feeding it to `jq`'s `tonumber`, which rejects `"8\n"`.

### Agent Safety Rails *(0.16.1)*

Four habits that keep an unattended agent from overspending or stalling:

1. **Cap what the agent can spend.** The account is prepaid, so the balance is the hard ceiling:
   fund only what the task needs. Give the agent its own key with a budget: `POST /keys` with the
   signed-in token (`Authorization: Bearer $TOKEN`, see signup above) and
   `{"name":"agent-1","scopes":["read","rent","manage"],"daily_budget_usd":20}`
   (`monthly_budget_usd`, `max_budget_usd`, `pod_visibility` `own`|`account` also accepted; scopes are
   listed by `GET /keys/scopes`). At the budget the key's pods are deleted and rents answer
   402 `API_KEY_BUDGET_EXCEEDED`; `PATCH /keys/{id}` changes the budget.
   `lium billing history` / SDK `billing_statement()` show what the ledger charged, removed pods included.
2. **A deadline on every pod**: `lium up --gpu H100 --budget 12.50 --ttl 6h` — the earlier of the two
   removes it. SDK: `with lium.rental(executor_id=…, name=…) as pod:` removes the pod however the
   block ends; `lium.cap_spend(pod, budget_usd=12.5)` schedules removal at that spend.
3. **Wait for the service, not just the pod**: `wait_ready(pod, ready_port=8000)` returns only when
   the port answers inside the pod (a vLLM template is RUNNING minutes before it serves).
4. **Sold out?** `lium request B300 -n 8` notifies the providers who list that GPU instead of
   polling `lium ls` in a loop; `lium spend` shows burn per hour and runway.

**Error → what to do** (CLI exit code / SDK exception):

| Exit | SDK | Meaning | Do |
|------|-----|---------|----|
| `3` (401) | `LiumAuthError` | bad or revoked key | `lium whoami`; fix `LIUM_API_KEY` — do not retry |
| `6` | `LiumInsufficientBalanceError` (`.required`, `.available`) | balance too low | fund (Non-Interactive Funding), then retry once |
| `6` | `LiumBudgetExceededError` (`.window`) | the key's own budget hit | stop; a human raises it (`PATCH /keys/{id}`) |
| `6` | `LiumScopeError` (`.scope`) | key lacks a scope (`rent`, `billing` …) | use a key with that scope; funds will not help |
| `3` (429/5xx) | `LiumRateLimitError` / `LiumServerError` | transient | reads are already retried 3×; for a rent check `lium ps` for your pod **name** before re-sending |
| — | `PodStartError` (`.cause`) | pod failed to start | `lium rm` it, rent another node |
| — | `ClusterNotListedError` | cluster rent may have gone through | `lium clusters ps` before any retry |

### Verify What You Paid For

`lium up --verify-gpus` counts the GPUs over SSH after the pod is ready and exits 1
on a mismatch; with `--strict-gpus` it also removes the pod. To check by hand,
right after `up`:

```bash
lium ps "$NAME" --format json | jq '.[0] | {gpu_count, price_per_hour, config}'   # the node's GPUs and the pod's $/h — what a whole-node rent is billed for
lium exec "$NAME" "nvidia-smi -L"                                                # what the container sees
lium exec "$NAME" "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader"
```

If either number is below what you asked for, `lium rm` the pod immediately and
rent again (another executor: pass its `id` from `lium ls --format json` as
`NODE_ID`; `lium up` accepts the HUID since 0.3.0 (lium#153) and rejects it in every
release before that). Keep the `nvidia-smi -L` output; it is the evidence for
a refund.

### Pod Gotchas — The First Hour

Observed on the default `daturaai/pytorch` templates (Ubuntu 24.04). Check with
`mount | grep -E ' /root | /workspace '`, `nvidia-smi`, `python -c "import torch; print(torch.__version__, torch.cuda.get_arch_list())"`.

- **Use `/workspace`, not `/root`.** The home directory is an encrypted FUSE mount
  (`gocryptfs`): model loads from it are several times slower, it pegs a CPU core
  during heavy I/O, and multi-process caches (Triton, torch.compile) misbehave on
  it. Put venvs, `HF_HOME`, datasets, checkpoints and outputs under `/workspace`.
  **Nothing on a pod is a safe only copy.** A reboot, a template switch or the stop
  at an empty balance can delete files on the pod. Attached Volumes survive that
  stop. Top up before they are deleted: Lium can delete attached Volumes if cleanup
  checks still see a balance of −$5 or below after at least 48 hours
  (https://docs.lium.io/pod-users/volumes#billing). A top-up does not bring a deleted
  Volume back: bring the balance above 0, or the next cleanup can delete it again, and
  contact support with its ID immediately, because support must complete
  the restore within seven days of the deletion, and do not delete its workspace before
  that, or the restore is refused. Keep a copy of what you can't lose,
  checkpoints too, outside Lium.
- **Machine down?** `lium move` puts the pod on another machine and deletes the old one.
  Read [lium move](references/cli-commands.md#lium-move) first: what is lost, what to ask the user.
- **Weights: `HF_HOME=/workspace/hf` + `hf_transfer`.**
  `pip install "huggingface_hub[hf_transfer]"`, then
  `export HF_HOME=/workspace/hf HF_HUB_ENABLE_HF_TRANSFER=1` before any download
  — multi-GB/s on most nodes instead of a few hundred MB/s. Gated models need
  `HF_TOKEN`. Download once, detached, before starting the GPU job.
- **PEP 668**: system `pip` refuses to install. Use a venv under `/workspace`
  (`--system-site-packages` keeps the image's torch) or `uv`; see the pitfall
  above.
- **Blackwell needs a matching torch.** B200 / B300 / RTX PRO 6000 / RTX 5090 are
  `sm_100` / `sm_103` / `sm_120`. A torch built for CUDA 12.6 has no kernels for
  them and fails on the first CUDA call (`no kernel image is available`). Pick a
  `cuda12.8` or `cuda13.0` template tag (`-t <id>`), or reinstall:
  `pip install --upgrade torch torchvision --index-url https://download.pytorch.org/whl/cu130`
  (`cu128` also works). Verify with `torch.cuda.get_arch_list()`.
- **FlashAttention-3 is Hopper-only** (H100/H200). On Blackwell use
  FlashAttention-4 (beta) or PyTorch SDPA's cuDNN/flash backends; building FA3
  there wastes 20+ minutes and then fails at runtime. Most serving stacks
  (vLLM, SGLang) pick a working backend on their own — prefer their wheels over
  building kernels. Building anything CUDA needs `nvcc`, which the base image
  does not ship (`-devel` tags do).
- **Missing tools**: `ffmpeg`, `rsync`, `nvcc`, `tesseract`, `jq`, `tmux` are not
  installed. `apt-get update && apt-get install -y ...` first — as root, no sudo.
- **`exec` blocks on background children**: start long jobs with
  `nohup setsid ... > log 2>&1 < /dev/null &` (pitfall above) and poll the log.
- **Container restarts happen.** A pod can restart without any action from you;
  GPU jobs die and files can be lost (see above). Write checkpoints to `/workspace`,
  copy them off the pod, make jobs resumable, and note `uptime` /
  `ps -p 1 -o etimes=` when a job vanished.
- **Ports**: only the ports in `lium ps --format json | jq '.[0].ports'` are
  reachable from outside (internal → external map). Bind servers to `0.0.0.0`
  on an internal port from that map, or use `lium port-forward`.
- **vLLM's key leaves paths open**: `POST /invocations` needs no key even with `--api-key` set
  (https://docs.vllm.ai/en/latest/usage/security.html). So give vLLM no port at all: let it listen on
  a Unix socket (`--uds`) and reach that over an SSH tunnel. Look the pod up by its exact `id`; `lium exec`,
  `lium ps <pod>` and `lium port-forward` also match row numbers and names, and another pod can be
  named like yours. First close everything on your computer that passes `LOCAL_PORT` on to others (SSH
  forwards `-R`, `-L` and `-D`, tunnel services, proxies) and keep it closed while the tunnel runs: through
  it strangers would reach the paths that need no key. Run both steps on the same computer, the first
  connection pins the pod's host key there:
  ```bash
  # VLLM_API_KEY is set in your environment. It goes over SSH's input: in no file and no command line
  POD_ID='...'; KEY_FILE="$HOME/.ssh/id_ed25519"; LOCAL_PORT=18000   # id from `lium ps --format json`
  # a new socket for every start, so a second model leaves the first one's alone
  SOCKET="/root/vllm-$(date +%s)-$RANDOM.sock"; echo "$SOCKET"
  unset SSH_ARGS
  SSH_COMMAND=$(env -u LIUM_SSH_INSECURE lium ps --format json |
    jq -er --arg id "$POD_ID" '.[] | select(.id == $id) | .ssh_command // empty') &&
  eval "SSH_ARGS=(${SSH_COMMAND#ssh })"

  # start vLLM (put your model and flags in; no --host, no --port), its log is $SOCKET.log
  command ssh -F none -i "$KEY_FILE" "${SSH_ARGS[@]:?no pod}" "SOCKET=$SOCKET"'; umask 077
    IFS= read -r VLLM_API_KEY && [ -n "$VLLM_API_KEY" ] || exit 1
    export VLLM_API_KEY
    nohup setsid vllm serve Qwen/Qwen3-8B --uds "$SOCKET" > "$SOCKET.log" 2>&1 < /dev/null &' \
    <<< "${VLLM_API_KEY:?}"

  # the tunnel, stays in the foreground; it ends at once when the local port is taken.
  # To reconnect, run only this step again with the same SOCKET
  command ssh -F none -i "$KEY_FILE" -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
    -L "127.0.0.1:$LOCAL_PORT:$SOCKET" "${SSH_ARGS[@]:?no pod}"
  ```
  Send the key to `127.0.0.1:<local port>` only while `lsof -iTCP@127.0.0.1:<local port> -sTCP:LISTEN`
  shows the `ssh` process **this** command started. Configure the client to bypass HTTP proxies for
  `localhost` and `127.0.0.1`. The base URL for an OpenAI client is `http://127.0.0.1:<local port>/v1`;
  to check by hand, `GET /v1/models` with the key, it answers once the model is loaded. Use the tunnel
  only where you trust everyone on this computer and in the pod. Public address: an HTTPS proxy in front
  that checks the key on every path and passes only the exact routes your clients need.

### Moving Data

```bash
# Upload: lium handles it (single file, or a directory with lium rsync)
lium scp "$NAME" ./config.yaml /workspace/config.yaml
lium rsync "$NAME" ./src /workspace/src

# Download a directory: plain rsync over the pod's ready ssh command (lium ps --format json
# `ssh_command`: -p, the pinned host key, root@host; add -i, drop the trailing root@host for -e)
SSH_COMMAND=$(lium ps "$NAME" --format json | jq -r '.[0].ssh_command')
rsync -a --partial --inplace --progress --bwlimit=20000 \
  -e "${SSH_COMMAND% root@*} -i $HOME/.ssh/id_ed25519" \
  "${SSH_COMMAND##* }:/workspace/out/" ./out/
```

- `--partial --inplace` makes a dropped transfer resumable; `--bwlimit` (KB/s)
  keeps one pull from starving the rest of the job.
- No `-z` for media, checkpoints, parquet or anything already compressed.
- Throughput out of a pod varies a lot (from ~100 KB/s to multi-MB/s); when a
  big pull is slow, sync **pod to pod** to a cheap 1-GPU pod and tear the
  expensive one down, then pull from the cheap pod at leisure.

Pod-to-pod copy (source pod pushes to destination pod over SSH; both need
`rsync` installed):

```bash
SRC=render-pod; DST=edit-pod
read -r DHOST DPORT < <(lium ps "$DST" --format json | jq -r '.[0].ssh_cmd | capture("@(?<h>\\S+).*-p (?<p>\\d+)") | "\(.h) \(.p)"')
# one-time trust: a key on SRC, authorised on DST
PUB=$(lium exec "$SRC" --json "test -f ~/.ssh/id_p2p || ssh-keygen -q -t ed25519 -N '' -f ~/.ssh/id_p2p; cat ~/.ssh/id_p2p.pub" | jq -r '.results[0].stdout' | tr -d '\n')
lium exec "$DST" "mkdir -p ~/.ssh && grep -qxF '$PUB' ~/.ssh/authorized_keys 2>/dev/null || echo '$PUB' >> ~/.ssh/authorized_keys"
# the copy itself (detach it like any long job when it is large)
lium exec "$SRC" "rsync -a --partial --inplace -e 'ssh -p $DPORT -i ~/.ssh/id_p2p -o StrictHostKeyChecking=accept-new' /workspace/out/ root@$DHOST:/workspace/in/"
```

### Watch the GPUs

A pod that is quietly idle costs the same as one that is busy. Sample utilisation
into a CSV on the pod as soon as the job starts; it is also your evidence when a
job stalls or a GPU is missing.

```bash
lium exec "$NAME" "mkdir -p /workspace/logs; nohup setsid nvidia-smi --query-gpu=timestamp,index,utilization.gpu,memory.used,memory.total,power.draw --format=csv -l 60 > /workspace/logs/gpu.csv 2>&1 < /dev/null & echo \$!"
lium exec "$NAME" "tail -n 8 /workspace/logs/gpu.csv"      # one line per GPU per minute
lium exec "$NAME" "nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader"   # one-shot
```

Zero utilisation across all GPUs for more than a few minutes means the job is
stuck on CPU work, on I/O from `/root`, or has crashed — check the log before the
bill grows.

### Cost Hygiene

- **Always `--ttl`** (or `--until`). It is scheduled once the pod is RUNNING; a
  pod that never got there has no TTL — `lium ps` and `lium rm` it yourself.
  Extend a TTL with `lium rm <pod> --in 4h` (schedules a new removal) and see
  what is scheduled with `lium schedules list`.
- **Check the meter**: `lium ps --format json | jq '.[] | {name, price_per_hour, spent_usd, uptime}'`
  — `spent_usd` is uptime × price, computed client-side. Multi-GPU nodes are
  billed for the whole node from the moment the rent is accepted — before `up`
  returns — including the image pull, the readiness wait and your setup time.
- **Never keep an 8-GPU node for CPU work.** Downloads, preprocessing, video
  encoding, editing and uploads belong on the cheapest node in `lium ls`
  (`--sort price_per_hour --limit 5`) or on your own machine. Copy pod-to-pod,
  `rm` the big node, continue on the cheap one.
- **One `up` per pod name.** If `up` times out or errors after "Renting
  machine", run `lium ps` before retrying — the pod may exist (and bill) already.
  Retrying blindly has produced two pods for one request.
- **Tear down and prove it**: `lium rm "$NAME" -y && lium ps --format json | jq length`
  — expect `0` (or the count you intend to keep). `lium rm -a -y` ends everything.
- Keep the `nvidia-smi -L` and `lium ps --format json` snapshots from step 3 of
  the playbook; billing disputes need them.

### Only What the Released CLI Has

This skill describes the latest released CLI and nothing that is not released. A mark such as *(0.16.1)* says the feature is in that release, and an older CLI can lack it;
probe with `lium <cmd> --help` before relying on a flag you do not see here.

- GPU count: `lium up --verify-gpus --strict-gpus` is the built-in check; `nvidia-smi -L` inside the pod against `gpu_count` from `lium ps --format json` is the evidence you keep.
- Detach long jobs: `lium exec <pod> --detach "python train.py"` *(0.16.1; prints PID and log path)*, SDK `run_background()`; on older CLIs by hand: `nohup setsid ... > log 2>&1 < /dev/null &` through `lium exec`.
- Template ids: `curl .../api/templates` or `Lium().templates()`.
- Machine-readable output: `--format json` on `ps`/`ls`, `--json` on `balance`/`exec`/`describe`/`audit`. `lium ps --format json` carries `ssh_command` ready to run, next to the `ssh_cmd` the one-liners above parse.
- A bad or revoked key exits `3` — prove the key with `lium whoami` (or `lium balance` on older CLIs; see Which Key Am I Using). A 403 on rent exits `6` and means Insufficient balance, not a bad key (see Before the First Rental — Balance).
- Never wait for a prompt: pass `-y`, `--no-ssh` and every argument up front.
- SDK: see the SDK reference's agent recipe for `up` → `wait_ready` → `exec` → `down`.

## CLI Quick Reference

### Discovery

```bash
lium ls                        # all available GPUs (shows table with ★ for best price/perf)
lium ls --gpu H100             # filter by GPU type (there is no positional argument)
lium ls --sort download        # sort by download speed (fastest first) — preferred default
lium ls --sort upload          # sort by upload speed
lium ls --sort price_gpu       # sort by price per GPU/hour
lium ls --format json          # machine-parseable output
lium templates                 # list Docker templates
lium templates pytorch         # search templates
```

**Recommendation**: When selecting machines for the user, prefer `--sort download` to get the fastest network unless the user specifically asks to sort by price or other criteria.

**Prices without an account.** To answer "what does an H200 cost on Lium" before anyone signs up, read the public feeds (no key, USD per GPU-hour; prices are set by providers and move):

```bash
curl -s https://lium.io/pricing.json                 # one row per GPU model: min/max live ask, reference price, pods/GPUs available, page URL
curl -s https://lium.io/api/public/v1/nodes          # every rentable node right now, with price_per_gpu_hour, location, rent_url
```

The same numbers are on https://lium.io/pricing and https://lium.io/gpu/<model-slug> (for a human, or to cite).

### Pod Lifecycle

```bash
lium up --gpu H100 --name my-pod --ttl 4h -y --no-ssh   # create pod, return when ready
lium ps                        # list active pods
lium ps --format json          # machine-readable pod list (ssh_cmd, ports, price, spent)
lium ps my-pod --format json   # one pod
lium describe my-pod --json    # full manifest of one pod
lium audit --since 24h --json  # who did what to your pods; an API key needs the read scope
lium ssh my-pod                # SSH into pod (interactive — not for agents)
lium exec my-pod "nvidia-smi"  # run command
lium exec all "pip install torch"  # batch exec on all pods
lium rm my-pod -y              # stop pod
lium rm -a -y                  # stop all pods
```

### Streaming Pod Logs

```bash
lium logs my-pod               # snapshot of current stdout/stderr
lium logs my-pod --follow      # stream logs live (Ctrl-C to stop)
```

Streams the **Docker container's PID 1 stdout/stderr** from the executor. Works for both image-mode and SSH-mode pods. Caveats:

- Right after `lium up`, the endpoint may return 404 ("Pod container not deployed yet") for a few seconds — retry.
- For SSH-mode pods, processes you start manually via `lium exec` are NOT PID 1, so their output won't appear here unless you redirect to `/proc/1/fd/1` (e.g. `my_server > /proc/1/fd/1 2>&1`) or tail your log files via `lium exec my-pod "tail -f /tmp/out.log"`.

### File Transfer

```bash
lium scp my-pod ./train.py                    # upload to ~ (/root) on the pod
lium scp my-pod ./data.csv /workspace/data/   # upload to a specific path
lium scp my-pod /workspace/out/final.mp4 ./ -d  # download one file
lium scp all ./config.json                    # upload to all pods
lium rsync my-pod ./project /workspace/project  # sync a local directory TO the pod (upload only)
```

`lium rsync` is upload-only and takes no flags. Pull directories back with plain
`rsync` over the pod's SSH endpoint (`ssh_cmd` from `lium ps --format json` gives
host and port; see `lium rsync` in the CLI reference).

### Pod Targeting

Pods accept: name, index from `lium ps`, comma-separated (`1,2,3`), or `all`.

### Output Formats

Always use `--format json` when parsing output programmatically:

```bash
lium ls --format json | python -c "import json,sys; print(json.load(sys.stdin))"
lium ps --format json | python -c "import json,sys; print(json.load(sys.stdin))"
```

Never read node ids or prices off the `lium ls` table: it shows the HUID, which `lium up`
before 0.3.0 rejects, and CLIs before 0.0.40 also drop the **Id** column and truncate prices to `0…` at 80
columns. The JSON has every field: `id` (UUID — what every `lium up` accepts), `huid` (the short
name the table shows; accepted by `lium up` since 0.3.0 (lium#153), refused by every
release before it, 0.2.0 included), `price_per_hour`,
`price_per_gpu_hour`, `gpu_count`, `download_mbps`, `upload_mbps`, `country`.

`--format [table|json]` exists on `lium ls` and `lium ps` (on 0.0.37/0.0.38
`lium ps --json` is rejected). `--json` — a plain flag, not a format choice — is taken by
`lium describe`, `lium exec`, `lium audit`, `lium fund`, `lium balance`,
`lium signup`, `lium topup create`, `lium topup currencies`, and by the whole
`lium provider` group (set it on the group: `lium provider --json node list`).
On 0.0.37/0.0.38 `lium templates` and `lium up` have neither, and neither does
anything else. Since 0.0.39 (lium#217) `--json` is an alias of `--format json` on
`ls`, `ps` and `templates` (so `lium ps --json` works), `templates --format json`
prints the ids, and `LIUM_OUTPUT=json` makes every failure a JSON envelope on
stderr; `lium up` still has no JSON output.

## End-to-End Agent Workflow

Complete flow for setting up and renting a GPU pod:

```bash
# 1. Install lium (if not present)
if ! command -v lium >/dev/null 2>&1; then
  curl -fsSL https://raw.githubusercontent.com/Datura-ai/lium/main/scripts/install.sh | bash
  export PATH="$HOME/.lium/bin:$PATH"
fi

# 2a. No account, no mailbox → fingerprint signup, no human needed. Save `fingerprint` for the
#     user (dashboard login, shown once). If api_key is null, mint one after signing in with it.
curl -fsS -X POST https://lium.io/api/auth/signup -H 'Content-Type: application/json' -d '{}'
lium config set api.api_key <API_KEY_FROM_RESPONSE>

# 2b. No account, but a human can click the confirmation link → ask for their real email
lium signup --email <USER_EMAIL>

# 2c. Existing account → two-step headless auth instead
lium init --no-browser
# → parse URL and session ID from output, show URL to user
# → wait for user to confirm they approved
lium init --session <SESSION_ID>

# 3. Verify the key (lium ls lists public data and succeeds with any key; a bad key exits 3 here since 0.0.31)
lium balance --json
# A zero balance means signup credit did not land; fund the account before renting.

# 4. Find suitable GPU (sort by speed by default)
lium ls --gpu H100 --sort download

# 5. Create pod (non-interactive! --no-ssh returns instead of opening a session).
#    --verify-gpus compares the billed count with nvidia-smi over SSH; --strict-gpus removes a wrong pod.
lium up --gpu H100 --name work-pod --ttl 6h --verify-gpus --strict-gpus -y --no-ssh \
  || { lium ps work-pod --format json | grep -q '"id"' && lium rm work-pod -y; exit 1; }   # exit 1 can leave a billing pod (pod_not_ready)

# 6. Read the pod record (up has no JSON output)
lium ps work-pod --format json

# 7. Use the pod
lium scp work-pod ./code.py /workspace/code.py
lium exec work-pod "cd /workspace && python code.py"

# 8. Cleanup
lium rm work-pod -y
lium ps                                        # confirm nothing is left billing
```

## Run One Python Function on a GPU (no pod scripting)

When the task is "run this function on a GPU and give me the result" — a benchmark, an inference, an embedding batch — use `@lium.machine` from the SDK instead of `up` / `scp` / `exec` / `rm` by hand. It rents the cheapest matching node, ships the function, installs the requirements once, streams the function's output, returns the result (or re-raises its exception) and removes the pod. Cost is bounded: the pod is scheduled for removal at `timeout + 15 min` (plus `keep_warm`) from the moment it is rented. Everything in this section beyond `machine`, `template_id`, `cleanup` and `requirements` **needs 0.0.40 (lium#208)**: on 0.0.37–0.0.39 the decorator takes only those four, picks the first node whose name contains the string, installs `requirements` into an isolated venv (so torch must be listed there too), matches `machine` as a substring of the node's name (`"H200"`; the `"1xH200"` form is 0.0.40 too), and results must be JSON-serialisable.

```python
import lium

@lium.machine(machine="RTX4090", requirements=["transformers", "accelerate"], timeout=600, keep_warm=300)
def generate(prompt: str) -> str:
    import torch                                  # import INSIDE the function; only its def travels
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained("HuggingFaceTB/SmolLM2-135M-Instruct")
    model = AutoModelForCausalLM.from_pretrained("HuggingFaceTB/SmolLM2-135M-Instruct", dtype=torch.bfloat16, device_map="cuda")
    ids = tok.apply_chat_template([{"role": "user", "content": prompt}], return_tensors="pt", add_generation_prompt=True).to("cuda")
    out = model.generate(ids, max_new_tokens=64, do_sample=False, pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][ids.shape[-1]:], skip_special_tokens=True).strip()

try:
    print(generate("Who discovered penicillin?"))    # cold: ~1-2 min (rent, boot, install); warm: ~20 s
    print(generate("Name one antibiotic."))          # reuses the warm pod
except Exception as e:                                # a builtin raised remotely: the same type, e.__cause__ is lium.RemoteExecutionError;
    cause = e.__cause__ if isinstance(e.__cause__, lium.RemoteExecutionError) else None   # a timeout, no node, a failed rental: no cause
    print(type(e).__name__, e, cause.remote_traceback if cause else "")
finally:
    generate.close()                                  # remove the warm pod now (else: keep_warm + 2 min later)
```

Rules that save a failed call: `machine` is `"<count>x<gpu>"` / `"<gpu>"` (`"1xH200"`, `"RTX4090"`; count defaults to 1 — `"A100"` is one A100, not eight). Import inside the function; a module-level import/constant/helper used inside is refused at definition time (it would be a `NameError` on the pod). Return plain Python types (`str()`, `.tolist()`, `.cpu().numpy()`), not tensors or `torch.__version__`. Torch is already on the default template — do not put it in `requirements` (since 0.0.40 the venv sees the image's packages; before that it does not — list it there). `f.map(items)` runs a batch on one pod; `f.local(x)` or `LIUM_MACHINE_LOCAL=1` runs the function locally for tests; `quiet=True` drops the `[lium]` progress lines (the function's own prints still stream). Like the rest of this section (`timeout`, `keep_warm`, `close()`, `RemoteExecutionError`, the node pick), every one of these (map, local, LIUM_MACHINE_LOCAL, quiet) is 0.0.40 (lium#208) — not one of them exists on 0.0.37–0.0.39.

## Detailed References

- **Full CLI command reference**: [references/cli-commands.md](references/cli-commands.md) (also at https://raw.githubusercontent.com/Datura-ai/lium-skill/main/lium/references/cli-commands.md) — all commands, flags, volumes, backups, scheduling, port-forward, etc.
- **Python SDK reference**: [references/sdk-reference.md](references/sdk-reference.md) (also at https://raw.githubusercontent.com/Datura-ai/lium-skill/main/lium/references/sdk-reference.md) — programmatic access via `lium.sdk.Lium` (real signatures, models, exceptions), an end-to-end agent recipe, and the `@machine` decorator.
