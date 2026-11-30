"""Генерирует APEX-подобный tensor-type map для qwen35moe (40 слоёв)."""
import sys

out = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "25a"

profiles = {
    # expert: (edge0-4/35-39, near5-9/30-34, middle10-29)
    "25a": dict(exp=("q3_K", "q2_K", "q2_K"), shexp=("q6_K", "q5_K", "q4_K"), attn=("q4_K", "q3_K", "q3_K")),
    "28": dict(exp=("q3_K", "q3_K", "iq2_s"), shexp=("q5_K", "q4_K", "q4_K"), attn=("q4_K", "q3_K", "q3_K")),
    "26k": dict(exp=("q2_K", "q2_K", "q2_K"), shexp=("q5_K", "q4_K", "q4_K"), attn=("q3_K", "q3_K", "q3_K")),
    "25iq": dict(exp=("q2_K", "q2_K", "iq2_s"), shexp=("q5_K", "q4_K", "q4_K"), attn=("q3_K", "q3_K", "q3_K")),
    "25tight": dict(exp=("q2_K", "q2_K", "iq2_xs"), shexp=("q5_K", "q4_K", "q3_K"), attn=("q3_K", "q3_K", "q2_K")),
}
p = profiles[mode]
lines = []
for i in range(40):
    if i <= 4 or i >= 35:
        band = 0
    elif i <= 9 or i >= 30:
        band = 1
    else:
        band = 2
    pref = f"blk.{i}."
    for suffix in ("ffn_gate_exps", "ffn_up_exps", "ffn_down_exps"):
        lines.append(f"{pref}{suffix}={p['exp'][band]}")
    for suffix in ("ffn_gate_shexp", "ffn_up_shexp", "ffn_down_shexp"):
        lines.append(f"{pref}{suffix}={p['shexp'][band]}")
    for suffix in ("attn_q", "attn_k", "attn_v", "attn_output", "attn_gate",
                   "attn_qkv", "ssm_alpha", "ssm_beta", "ssm_out"):
        lines.append(f"{pref}{suffix}={p['attn'][band]}")
if mode in ("26k", "25iq"):
    lines.append("output.weight=q5_K")
    lines.append("token_embd.weight=q3_K")
if mode == "25tight":
    lines.append("output.weight=q4_K")
    lines.append("token_embd.weight=q2_K")
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print(out, mode, len(lines), "lines")
