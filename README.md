# SentinelTEMPO Whitelist Quest Auto-Solver

Standalone Python script (zero dependencies — stdlib only) that automates the 4-step SentinelTEMPO whitelist quest.

## Setup

```bash
git clone https://github.com/gameswhit/sentinel-quest-solver.git
cd sentinel-quest-solver
python3 sentinel_quest.py --help
```

## Quick Start

### Full Auto (one command)

```bash
python3 sentinel_quest.py auto --twitter @YourHandle --wallet 0xYourTempoAddress
```

This will:
1. Start the quest with your Twitter handle
2. Solve all 10 math questions
3. Wait 60 seconds (natural delay) before submitting
4. Prompt you to tweet, then verify
5. Complete the quest and register your wallet

### Step-by-Step

```bash
# Step 1: Start quest
python3 sentinel_quest.py start --twitter @YourHandle

# Step 2: Solve math challenge
python3 sentinel_quest.py solve --quest-id <uuid>

# Step 3: Post tweet (manually), then verify
python3 sentinel_quest.py verify --quest-id <uuid> --tweet-url "https://x.com/.../status/..."

# Step 4: Complete quest
python3 sentinel_quest.py complete --quest-id <uuid> --wallet 0xYourTempoAddress
```

## Math Solver

Supports all 5 question types:

| Type | Method |
|------|--------|
| Polynomial evaluation | Direct coefficient parsing + power evaluation |
| 3x3 Matrix determinant | Cofactor expansion (Sarrus' rule) |
| Modular exponentiation | Python `pow(a, b, m)` |
| 3-variable linear system | Cramer's rule with `fractions.Fraction` |
| Combinatorics C(n,k) | `math.comb(n, k)` |

## Flags

| Flag | Default | Description |
|------|---------|-------------|
| `--wait` | 60 | Seconds to wait before submitting answers (natural delay) |

## Requirements

- Python 3.7+ (stdlib only, no pip install needed)
- Twitter account with ≥50 followers
- Tempo wallet address

## ⚠️ Notes

- The quest has a **5-minute time window** and **max 3 attempts**
- 3 wrong attempts = permanent ban
- The `--wait` flag helps avoid detection by adding a natural delay before submission

## License

MIT
