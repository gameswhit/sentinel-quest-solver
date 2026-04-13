#!/usr/bin/env python3
"""
SentinelTEMPO Whitelist Quest Auto-Solver
==========================================
Automates the 4-step SentinelTEMPO whitelist quest:
  1. Start quest (Twitter handle + follower gate)
  2. Solve 10-question math challenge (5-min window, 3 attempts max)
  3. Tweet verification (code + "SentinelTEMPO" + finalAnswer)
  4. Complete quest (submit Tempo wallet address)

Usage:
  python3 sentinel_quest.py start --twitter @YourHandle
  python3 sentinel_quest.py solve --quest-id <uuid>
  python3 sentinel_quest.py verify --quest-id <uuid> --tweet-url <url>
  python3 sentinel_quest.py complete --quest-id <uuid> --wallet 0xYourAddress
  python3 sentinel_quest.py auto --twitter @YourHandle --wallet 0xYourAddress

GitHub: https://github.com/gameswhit/sentinel-quest-solver
"""

import argparse
import json
import math
import os
import re
import sys
import time
import urllib.request
import urllib.error
from fractions import Fraction

BASE_URL = "https://sentineltempo.onrender.com"

# ============================================================
# HTTP Helper
# ============================================================

def api_post(path: str, data: dict, timeout: int = 20) -> dict:
    """POST to the SentinelTEMPO API and return parsed JSON."""
    url = f"{BASE_URL}{path}"
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw), resp.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return json.loads(raw), e.code
        except json.JSONDecodeError:
            return {"error": raw}, e.code
    except Exception as e:
        return {"error": str(e)}, 0


# ============================================================
# Math Solvers
# ============================================================

def solve_polynomial(prompt: str) -> str:
    """Evaluate P(x) or f(x) at a given x value."""
    x_match = re.search(r'[Pfp]\(\s*(-?\d+)\s*\)', prompt)
    x_val = int(x_match.group(1)) if x_match else 0

    eq_match = re.search(r'=\s*(.+?)\.?\s*(?:Calculate|What|Evaluate)', prompt, re.DOTALL)
    if not eq_match:
        eq_match = re.search(r'=\s*(.+?)$', prompt, re.DOTALL)
    if not eq_match:
        return "ERROR"

    poly_str = eq_match.group(1).strip().replace(' ', '')
    result = 0
    terms = re.findall(r'([+-]?[^+-]+)', poly_str)
    for term in terms:
        term = term.strip()
        if not term:
            continue
        m = re.match(r'^([+-]?)(\d*)x\^(\d+)$', term)
        if m:
            sign = -1 if m.group(1) == '-' else 1
            coef = int(m.group(2)) if m.group(2) else 1
            result += sign * coef * (x_val ** int(m.group(3)))
            continue
        m = re.match(r'^([+-]?)(\d*)x$', term)
        if m:
            sign = -1 if m.group(1) == '-' else 1
            coef = int(m.group(2)) if m.group(2) else 1
            result += sign * coef * x_val
            continue
        m = re.match(r'^([+-]?\d+)$', term)
        if m:
            result += int(m.group(1))
    return str(result)


def solve_matrix_determinant(prompt: str) -> str:
    """Compute determinant of a 3x3 matrix extracted from the prompt."""
    nums = re.findall(r'-?\d+', prompt)
    if len(nums) < 9:
        return "ERROR"
    a, b, c, d, e, f, g, h, i = map(int, nums[-9:])
    return str(a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g))


def solve_modular_exponentiation(prompt: str) -> str:
    """Compute a^b mod m using Python's built-in pow()."""
    nums = re.findall(r'(\d+)', prompt)
    if len(nums) < 3:
        return "ERROR"
    return str(pow(int(nums[-3]), int(nums[-2]), int(nums[-1])))


def solve_system_of_equations(prompt: str) -> str:
    """Solve a 3-variable linear system. Returns 'x,y,z'."""
    equations = []
    lines = prompt.strip().split('\n')
    for line in lines:
        s = line.replace(' ', '').replace('+-', '-').replace('-+', '-')
        m = re.match(r'([+-]?\d*)x([+-]\d+)y([+-]\d+)z=([+-]?\d+)', s)
        if m:
            def pc(s):
                if s in ('', '+'):
                    return 1
                if s == '-':
                    return -1
                return int(s)
            equations.append((pc(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))))

    if len(equations) < 3:
        return f"ERROR: found {len(equations)} equations"

    a1, b1, c1, d1 = equations[0]
    a2, b2, c2, d2 = equations[1]
    a3, b3, c3, d3 = equations[2]

    det = a1 * (b2 * c3 - b3 * c2) - b1 * (a2 * c3 - a3 * c2) + c1 * (a2 * b3 - a3 * b2)
    if det == 0:
        return "ERROR: singular"

    dx = d1 * (b2 * c3 - b3 * c2) - b1 * (d2 * c3 - d3 * c2) + c1 * (d2 * b3 - d3 * b2)
    dy = a1 * (d2 * c3 - d3 * c2) - d1 * (a2 * c3 - a3 * c2) + c1 * (a2 * d3 - a3 * d2)
    dz = a1 * (b2 * d3 - b3 * d2) - b1 * (a2 * d3 - a3 * d2) + d1 * (a2 * b3 - a3 * b2)

    x, y, z = Fraction(dx, det), Fraction(dy, det), Fraction(dz, det)

    def fmt(f):
        return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"

    return f"{fmt(x)},{fmt(y)},{fmt(z)}"


def solve_combinatorics(prompt: str) -> str:
    """Compute C(n, k) — number of combinations."""
    m = re.search(r'C\((\d+)\s*,\s*(\d+)\)', prompt)
    if not m:
        nums = re.findall(r'(\d+)', prompt)
        if len(nums) >= 2:
            return str(math.comb(int(nums[-2]), int(nums[-1])))
        return "ERROR"
    return str(math.comb(int(m.group(1)), int(m.group(2))))


SOLVERS = {
    "system_of_equations": solve_system_of_equations,
    "system": solve_system_of_equations,
    "matrix_determinant": solve_matrix_determinant,
    "matrix": solve_matrix_determinant,
    "modular_exponentiation": solve_modular_exponentiation,
    "modular": solve_modular_exponentiation,
    "polynomial": solve_polynomial,
    "combinatorics": solve_combinatorics,
    "combination": solve_combinatorics,
}


def solve_question(q: dict) -> str:
    """Solve a single question dict."""
    qtype = q.get("type", "").lower()
    prompt = q.get("prompt", "")
    solver = SOLVERS.get(qtype)
    if solver:
        return solver(prompt)
    # Auto-detect
    if "x^" in prompt or "P(x)" in prompt or "f(x)" in prompt:
        return solve_polynomial(prompt)
    if "determinant" in prompt.lower() or "matrix" in prompt.lower():
        return solve_matrix_determinant(prompt)
    if "mod" in prompt.lower():
        return solve_modular_exponentiation(prompt)
    if "equation" in prompt.lower() or "system" in prompt.lower():
        return solve_system_of_equations(prompt)
    if "choose" in prompt.lower() or "combination" in prompt.lower() or "C(" in prompt:
        return solve_combinatorics(prompt)
    return "UNKNOWN"


# ============================================================
# Quest Steps
# ============================================================

def step_start(twitter: str):
    """Step 1: Start quest."""
    print(f"\n🚀 Step 1: Starting quest for {twitter}")
    resp, status = api_post("/api/quest/start", {"twitter": twitter})
    if "error" in resp:
        print(f"❌ Error ({status}): {resp['error']}")
        sys.exit(1)
    quest_id = resp.get("questId")
    code = resp.get("code")
    print(f"✅ Quest started!")
    print(f"   questId: {quest_id}")
    print(f"   code:    {code}")
    return quest_id, code


def step_solve(quest_id: str, max_wait: int = 60):
    """Step 2: Start and solve the math challenge."""
    print(f"\n🧮 Step 2: Starting math challenge")
    resp, status = api_post("/api/quest/challenge/start", {"questId": quest_id})
    if "error" in resp:
        print(f"❌ Error ({status}): {resp['error']}")
        sys.exit(1)

    questions = resp.get("questions", [])
    expires = resp.get("expiresAt", "?")
    attempts = resp.get("attempts", 0)
    max_attempts = resp.get("maxAttempts", 3)
    time_window = resp.get("timeWindowSeconds", 300)

    print(f"✅ Challenge started: {len(questions)} questions")
    print(f"   Time window: {time_window}s | Expires: {expires}")
    print(f"   Attempts: {attempts}/{max_attempts}")
    print()

    for i, q in enumerate(questions, 1):
        qtype = q.get("type", "?")
        prompt_preview = q.get("prompt", "")[:100]
        print(f"  Q{i} [{qtype}]: {prompt_preview}")
        print(f"       Hint: {q.get('hint', '')}")

    # Wait a bit to appear more natural (configurable)
    wait_time = min(max_wait, time_window // 3)
    if wait_time > 0:
        print(f"\n⏳ Waiting {wait_time}s before submitting (to appear natural)...")
        for remaining in range(wait_time, 0, -5):
            print(f"   ⏰ {remaining}s remaining...", end="\r", flush=True)
            time.sleep(min(5, remaining))
        print(f"   ⏰ Submitting now!          ")

    # Solve all questions
    answers = []
    print(f"\n🔢 Solving...")
    for i, q in enumerate(questions, 1):
        ans = solve_question(q)
        answers.append(ans)
        qtype = q.get("type", "?")
        print(f"   Q{i} [{qtype}]: {ans}")

    print(f"\n📤 Submitting {len(answers)} answers...")
    resp, status = api_post("/api/quest/challenge/submit", {
        "questId": quest_id,
        "answers": answers,
    })

    if resp.get("solved"):
        final_answer = resp.get("finalAnswer", "?")
        correct = resp.get("correctCount", 0)
        total = resp.get("total", 0)
        print(f"\n🎉 ALL CORRECT! {correct}/{total}")
        print(f"🏆 finalAnswer: {final_answer}")
        return True, final_answer
    else:
        wrong = resp.get("wrongQuestions", [])
        correct = resp.get("correctCount", 0)
        total = resp.get("total", 0)
        remaining = resp.get("remainingAttempts", 0)
        print(f"\n⚠️  Partial: {correct}/{total} correct")
        print(f"   Wrong question indices: {wrong}")
        print(f"   Remaining attempts: {remaining}")
        # Show wrong questions for manual fix
        if wrong:
            print(f"\n   ❌ Wrong answers:")
            for idx in wrong:
                if 0 <= idx - 1 < len(questions):
                    q = questions[idx - 1]
                    print(f"      Q{idx} [{q.get('type','?')}]: {q.get('prompt','')[:120]}")
                    print(f"         Your answer: {answers[idx-1]}")
        return False, None


def step_verify(quest_id: str, tweet_url: str):
    """Step 3: Verify tweet."""
    print(f"\n🔍 Step 3: Verifying tweet...")
    resp, status = api_post("/api/quest/verify", {
        "questId": quest_id,
        "tweetUrl": tweet_url,
    })
    if resp.get("verified"):
        print(f"✅ Tweet verified!")
        return True
    print(f"❌ Verification failed ({status}): {resp.get('error', 'unknown')}")
    return False


def step_complete(quest_id: str, wallet: str):
    """Step 4: Complete quest with wallet address."""
    print(f"\n✅ Step 4: Completing quest...")
    resp, status = api_post("/api/quest/complete", {
        "questId": quest_id,
        "tempoAddress": wallet,
    })
    if "error" in resp:
        print(f"❌ Error ({status}): {resp['error']}")
        return False
    print(f"🎉 Quest completed!")
    print(f"   Twitter:     {resp.get('twitter', '?')}")
    print(f"   Wallet:      {resp.get('tempoAddress', '?')}")
    print(f"   Completed:   {resp.get('completedAt', '?')}")
    return True


# ============================================================
# CLI Commands
# ============================================================

def cmd_start(args):
    twitter = args.twitter
    if not twitter.startswith("@"):
        twitter = "@" + twitter
    quest_id, code = step_start(twitter)
    print(f"\n💾 Save these for later steps:")
    print(f"   --quest-id {quest_id}")
    print(f"\n🐦 Next: tweet this from {twitter}")
    print(f"   Code: {code}")
    print(f"   Include 'SentinelTEMPO' in the tweet")


def cmd_solve(args):
    success, final_answer = step_solve(args.quest_id, max_wait=args.wait)
    if success:
        print(f"\n💾 Save finalAnswer for tweet: {final_answer}")
    else:
        print(f"\n⚠️  Some answers were wrong. Review and fix manually, then re-run solve.")
        sys.exit(1)


def cmd_verify(args):
    success = step_verify(args.quest_id, args.tweet_url)
    if not success:
        sys.exit(1)


def cmd_complete(args):
    success = step_complete(args.quest_id, args.wallet)
    if not success:
        sys.exit(1)


def cmd_auto(args):
    """Full automation: start → solve → wait for tweet → verify → complete."""
    twitter = args.twitter
    if not twitter.startswith("@"):
        twitter = "@" + twitter
    wallet = args.wallet

    if not wallet.startswith("0x") or len(wallet) != 42:
        print(f"❌ Invalid wallet: {wallet}")
        print(f"   Must be 0x-prefixed, 42 chars total")
        sys.exit(1)

    print(f"{'='*60}")
    print(f"🛰️  SentinelTEMPO Whitelist Quest — Auto Mode")
    print(f"{'='*60}")
    print(f"   Twitter: {twitter}")
    print(f"   Wallet:  {wallet}")
    print(f"{'='*60}")

    # Step 1
    quest_id, code = step_start(twitter)

    # Step 2
    solved, final_answer = step_solve(quest_id, max_wait=args.wait)
    if not solved:
        print(f"\n❌ Math challenge failed. Review and retry.")
        sys.exit(1)

    # Step 3 — manual tweet
    print(f"\n{'='*60}")
    print(f"🐦 STEP 3 — POST A TWEET")
    print(f"{'='*60}")
    print(f"   From: {twitter}")
    print(f"   Must include:")
    print(f"     • Code:         {code}")
    print(f"     • Word:         SentinelTEMPO")
    print(f"     • finalAnswer:  {final_answer}")
    print(f"\n   Example:")
    print(f"     {code} SentinelTEMPO finalAnswer: {final_answer}")
    print(f"{'='*60}")

    tweet_url = input("\n   Enter tweet URL (https://x.com/...): ").strip()
    if not tweet_url:
        print("❌ No tweet URL provided.")
        sys.exit(1)

    success = step_verify(quest_id, tweet_url)
    if not success:
        sys.exit(1)

    # Step 4
    step_complete(quest_id, wallet)

    print(f"\n{'='*60}")
    print(f"🎉 ALL DONE! You're whitelisted!")
    print(f"{'='*60}")


# ============================================================
# Main
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="SentinelTEMPO Whitelist Quest Auto-Solver",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s start --twitter @YourHandle
  %(prog)s solve --quest-id <uuid>
  %(prog)s verify --quest-id <uuid> --tweet-url <url>
  %(prog)s complete --quest-id <uuid> --wallet 0xYourAddress
  %(prog)s auto --twitter @YourHandle --wallet 0xYourAddress
        """,
    )
    parser.add_argument("--wait", type=int, default=60,
                        help="Seconds to wait before submitting answers (default: 60, max: time_window/3)")

    sub = parser.add_subparsers(dest="command", help="Command to run")

    p_start = sub.add_parser("start", help="Start a new quest")
    p_start.add_argument("--twitter", required=True, help="Twitter handle (@YourHandle)")
    p_start.set_defaults(func=cmd_start)

    p_solve = sub.add_parser("solve", help="Start and solve the math challenge")
    p_solve.add_argument("--quest-id", required=True, help="Quest UUID")
    p_solve.set_defaults(func=cmd_solve)

    p_verify = sub.add_parser("verify", help="Verify tweet")
    p_verify.add_argument("--quest-id", required=True, help="Quest UUID")
    p_verify.add_argument("--tweet-url", required=True, help="Full tweet URL")
    p_verify.set_defaults(func=cmd_verify)

    p_complete = sub.add_parser("complete", help="Complete quest with wallet")
    p_complete.add_argument("--quest-id", required=True, help="Quest UUID")
    p_complete.add_argument("--wallet", required=True, help="Tempo wallet address (0x...)")
    p_complete.set_defaults(func=cmd_complete)

    p_auto = sub.add_parser("auto", help="Full automation (start → solve → tweet → verify → complete)")
    p_auto.add_argument("--twitter", required=True, help="Twitter handle (@YourHandle)")
    p_auto.add_argument("--wallet", required=True, help="Tempo wallet address (0x...)")
    p_auto.set_defaults(func=cmd_auto)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
