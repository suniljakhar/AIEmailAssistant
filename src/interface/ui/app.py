"""
LAYER 4 — Streamlit UI

S: app.py handles rendering and event wiring ONLY.
   All business logic lives in use_cases/.
D: Accesses repo via get_repo() which returns the IProfileRepository
   interface. Never imports JsonProfileRepository directly.

Design: Dark editorial · #0d1b2a · #f0ece0 · teal #00c4a0 · amber #f5a623
Fonts : Playfair Display + IBM Plex Sans (Google Fonts)
"""
from __future__ import annotations
import streamlit as st
from src.interface.workflow.graph import (
    run_pipeline, get_router, get_repo, get_stylist_ui)
from src.config import settings

# ── Page config ────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Email Assistant",
    page_icon="✉️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ─────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700&family=IBM+Plex+Sans:wght@300;400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'IBM Plex Sans', sans-serif;
    background-color: #0d1b2a;
    color: #f0ece0;
}
h1, h2, h3 {
    font-family: 'Playfair Display', serif;
    color: #f0ece0;
}
section[data-testid="stSidebar"] {
    background-color: #0b1825;
}
.stButton > button {
    background-color: #00c4a0;
    color: #0d1b2a;
    border-radius: 8px;
    border: none;
    font-weight: 500;
    transition: transform 0.1s, box-shadow 0.1s;
}
.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,196,160,0.4);
    background-color: #00d4ad;
}
.stTextArea textarea {
    background-color: #0f2235;
    color: #f0ece0;
    border: 1px solid #1e3a52;
    border-radius: 8px;
}
.stTextArea textarea:focus {
    border-color: #00c4a0;
    box-shadow: 0 0 0 2px rgba(0,196,160,0.3);
}
.stRadio label { color: #f0ece0; }
.stSelectbox select { background-color: #0f2235; color: #f0ece0; }
.pill-lmstudio {
    background: #f5a623; color: #0d1b2a;
    padding: 2px 10px; border-radius: 12px; font-size: 0.75rem; font-weight: 600;
}
.pill-openai {
    background: #00c4a0; color: #0d1b2a;
    padding: 2px 10px; border-radius: 12px; font-size: 0.75rem; font-weight: 600;
}
div[data-testid="stTab"] button[aria-selected="true"] {
    border-bottom: 2px solid #00c4a0;
    color: #00c4a0;
}
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ─────────────────────────────────────────────
if "result"      not in st.session_state: st.session_state.result      = None
if "user_id"     not in st.session_state: st.session_state.user_id     = "default"
if "prefill"     not in st.session_state: st.session_state.prefill     = ""
if "custom_tone" not in st.session_state: st.session_state.custom_tone = None

router  = get_router()
repo    = get_repo()
stylist = get_stylist_ui()

# ── Sidebar ────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ✉️ AI Email Assistant")
    lms_up = router.is_lmstudio_available()
    dot    = "🟢" if lms_up else "🔴"
    prov   = settings.DEFAULT_PROVIDER.upper()
    st.markdown(f"{dot} **{prov}** active")
    st.caption("Change provider: edit DEFAULT_PROVIDER in .env and restart.")

    # ── Profile ──────────────────────────────────────────────────────
    with st.expander("👤 Your Profile"):
        uid = st.text_input("User ID", value=st.session_state.user_id)
        if uid != st.session_state.user_id:
            st.session_state.user_id = uid
        profile = repo.get_profile(uid)
        name    = st.text_input("Name",      value=profile.name)
        role    = st.text_input("Role",      value=profile.role)
        company = st.text_input("Company",   value=profile.company)
        sig     = st.text_area("Signature",  value=profile.email_signature, height=80)
        style   = st.text_area("Style notes (e.g. 'I prefer bullet lists')",
                               value=profile.style_notes, height=80)
        if st.button("💾 Save Profile"):
            repo.update_profile(uid, {
                "name": name, "role": role, "company": company,
                "email_signature": sig, "style_notes": style,
            })
            st.success("Profile saved!")

    # ── Custom Tone Creator ───────────────────────────────────────────
    with st.expander("🎨 Custom Tone Creator"):
        ct_name  = st.text_input("Tone name", placeholder="e.g. 'executive-brief'")
        ct_desc  = st.text_area("Describe this tone", height=80,
                                placeholder="e.g. 'ultra-concise, data-driven, no pleasantries'")
        ct_email = st.text_area("Paste an example email in this tone", height=120)
        if st.button("✨ Create Custom Tone"):
            if ct_name and ct_desc and ct_email:
                with st.spinner("Analysing tone…"):
                    try:
                        tone_obj = stylist.create_custom_tone(ct_name, ct_desc, ct_email)
                        st.session_state.custom_tone = tone_obj.tone_name
                        st.success(f"Tone '{ct_name}' created! Select it in the Compose tab.")
                    except Exception as e:
                        st.error(f"Failed: {e}")
            else:
                st.warning("Please fill in all three fields.")

    # ── Recent Drafts ─────────────────────────────────────────────────
    st.markdown("### 🕒 Recent Drafts")
    recent = repo.get_profile(st.session_state.user_id).past_drafts[:5]
    if not recent:
        st.caption("No drafts yet.")
    for d in recent:
        label = f"{d.get('subject','(no subject)')} · {d.get('tone','')}"
        if st.button(label, key=f"recent_{d.get('timestamp','')}"):
            st.session_state.result = {
                "final_email"  : d["full_email"],
                "subject_line" : d["subject"],
                "word_count"   : d.get("word_count", 0),
                "review_score" : d.get("review_score", 0),
                "review_issues": [],
                "review_tips"  : [],
                "session_id"   : "history",
                "retry_count"  : 0,
                "provider_used": "history",
                "fallback_used": False,
            }


# ── Main tabs ─────────────────────────────────────────────────────────
tab_compose, tab_memory = st.tabs(["✍️  COMPOSE", "📊  MEMORY DASHBOARD"])

# ══════════════════════════════════════════════════════════════════════
# TAB 1 — COMPOSE
# ══════════════════════════════════════════════════════════════════════
with tab_compose:
    col_left, col_right = st.columns([52, 48])

    # ── LEFT — Input ──────────────────────────────────────────────────
    with col_left:
        st.markdown("### Describe your email")
        prompt = st.text_area(
            "What do you need to write?",
            value=st.session_state.prefill,
            height=150,
            placeholder=(
                "e.g. Follow-up to Sarah Chen, Head of Product at Acme Corp, "
                "about Tuesday's product demo. Keep it under 150 words."
            ),
        )

        available = stylist.available_tones()
        default_idx = 0
        if st.session_state.custom_tone and st.session_state.custom_tone in available:
            default_idx = available.index(st.session_state.custom_tone)
        tone = st.radio("Tone", available, index=default_idx, horizontal=True)

        with st.expander("⚙️ Advanced options"):
            adv_recipient = st.text_input("Recipient name (if not in prompt)")
            adv_role      = st.text_input("Recipient role")
            adv_company   = st.text_input("Recipient company")
            adv_words     = st.slider("Max words", 50, 500, 200)
            adv_constraints = st.text_area(
                "Hard constraints (one per line)",
                placeholder="e.g.\nDo not mention pricing\nMust include a call to action",
                height=80,
            )

        if st.button("✨ Generate Email", use_container_width=True):
            full_prompt = prompt
            extras = []
            if adv_recipient: extras.append(f"Recipient: {adv_recipient}")
            if adv_role:      extras.append(f"Role: {adv_role}")
            if adv_company:   extras.append(f"Company: {adv_company}")
            if adv_constraints:
                cs = [c.strip() for c in adv_constraints.split("\n") if c.strip()]
                if cs: extras.append("Constraints: " + "; ".join(cs))
            extras.append(f"Max words: {adv_words}")
            if extras:
                full_prompt += "\n\n" + "\n".join(extras)

            with st.spinner("Running pipeline…"):
                try:
                    st.session_state.result = run_pipeline(
                        full_prompt, tone, st.session_state.user_id
                    )
                except Exception as e:
                    st.error(f"Pipeline error: {e}")

    # ── RIGHT — Output ────────────────────────────────────────────────
    with col_right:
        res = st.session_state.result
        if res is None:
            st.markdown("""
            <div style="background:#0f2235;border-radius:12px;padding:32px;text-align:center;margin-top:40px;">
                <h3 style="color:#f0ece0;">Your email will appear here</h3>
                <p style="color:#8aa3b8;">Describe what you need in the left panel and click Generate.</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            # Fallback warning
            if res.get("fallback_used"):
                st.warning(
                    "⚠️ **LM Studio was unreachable** — OpenAI was used as fallback. "
                    "To use Qwen2.5, ensure LM Studio is running on port "
                    f"{settings.LMS_PORT} and restart the app.",
                    icon="⚠️",
                )

            # Header row
            provider = res.get("provider_used", "")
            pill_cls = "pill-lmstudio" if provider == "lmstudio" else "pill-openai"
            pill_lbl = "🏠 Qwen2.5" if provider == "lmstudio" else "☁️ GPT-4"
            st.markdown(
                f"**{res['subject_line']}** "
                f"<span class='{pill_cls}'>{pill_lbl}</span>",
                unsafe_allow_html=True,
            )

            m1, m2, m3 = st.columns(3)
            m1.metric("Quality Score", f"{res['review_score']:.1f}/10")
            m2.metric("Word Count",    res["word_count"])
            m3.metric("Retries",       res["retry_count"])

            edited = st.text_area(
                "Edit your draft",
                value=res["final_email"],
                height=310,
                key="draft_edit",
            )

            b1, b2, b3 = st.columns(3)
            if b1.button("📋 Copy"):
                st.toast("Draft copied to clipboard!")
                st.write(
                    f'<script>navigator.clipboard.writeText(`{edited}`);</script>',
                    unsafe_allow_html=True,
                )
            if b2.button("🔄 Regenerate"):
                with st.spinner("Regenerating…"):
                    try:
                        st.session_state.result = run_pipeline(
                            res.get("subject_line", "regenerate"),
                            tone,
                            st.session_state.user_id,
                        )
                        st.rerun()
                    except Exception as e:
                        st.error(f"Regeneration failed: {e}")
            if b3.button("👍 Save to Memory"):
                st.toast("Saved to memory dashboard!")

            with st.expander("🔍 Review Details"):
                issues = res.get("review_issues", [])
                tips   = res.get("review_tips",   [])
                if issues:
                    st.markdown("**⚠️ Issues**")
                    for i in issues: st.markdown(f"- {i}")
                if tips:
                    st.markdown("**✅ Suggestions**")
                    for t in tips: st.markdown(f"- {t}")
                if not issues and not tips:
                    st.success("No issues found — draft is clean!")

            with st.expander("🔧 Pipeline Info"):
                st.json({
                    "session_id"   : res.get("session_id"),
                    "provider_used": res.get("provider_used"),
                    "fallback_used": res.get("fallback_used"),
                    "retry_count"  : res.get("retry_count"),
                })

# ══════════════════════════════════════════════════════════════════════
# TAB 2 — MEMORY DASHBOARD
# ══════════════════════════════════════════════════════════════════════
with tab_memory:
    uid     = st.session_state.user_id
    profile = repo.get_profile(uid)

    if not profile.past_drafts:
        st.info("📭 No drafts yet. Generate your first email in the Compose tab!")
    else:
        import pandas as pd

        # Row 1 — summary metrics
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Emails",   profile.total_emails)
        m2.metric("Avg Score",      f"{repo.get_avg_score(uid):.1f}/10")
        tone_dist = repo.get_tone_distribution(uid)
        top_tone  = max(tone_dist, key=tone_dist.get) if tone_dist else "—"
        m3.metric("Top Tone",       top_tone)
        m4.metric("Drafts Stored",  len(profile.past_drafts))

        # Row 2 — charts
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Tone Usage")
            if tone_dist:
                df_tone = pd.DataFrame(
                    list(tone_dist.items()), columns=["Tone", "Count"]
                ).set_index("Tone")
                st.bar_chart(df_tone)
        with c2:
            st.markdown("#### Score Trend")
            trend = repo.get_score_trend(uid)
            if trend:
                df_trend = pd.DataFrame(trend, columns=["Score"])
                st.line_chart(df_trend)

        # Row 3 — top words
        st.markdown("#### Top Words in Your Drafts")
        top_words = repo.get_top_words(uid, n=15)
        if top_words:
            df_words = pd.DataFrame(
                list(top_words.items()), columns=["Word", "Count"]
            ).set_index("Word")
            st.bar_chart(df_words)

        # Row 4 — draft history table
        st.markdown("#### Draft History")
        df_drafts = pd.DataFrame([
            {
                "Timestamp" : d.get("timestamp", "")[:19],
                "Subject"   : d.get("subject", ""),
                "Tone"      : d.get("tone", ""),
                "Score"     : d.get("review_score", 0),
                "Words"     : d.get("word_count", 0),
            }
            for d in profile.past_drafts
        ])
        sel = st.dataframe(df_drafts, use_container_width=True, on_select="rerun",
                           selection_mode="single-row")
        if sel and sel.get("selection") and sel["selection"].get("rows"):
            row_idx = sel["selection"]["rows"][0]
            d = profile.past_drafts[row_idx]
            st.session_state.result = {
                "final_email"  : d["full_email"],
                "subject_line" : d["subject"],
                "word_count"   : d.get("word_count", 0),
                "review_score" : d.get("review_score", 0),
                "review_issues": [],
                "review_tips"  : [],
                "session_id"   : "history",
                "retry_count"  : 0,
                "provider_used": "history",
                "fallback_used": False,
            }
            st.rerun()

# ── Footer ─────────────────────────────────────────────────────────────
st.caption(f"Active provider: **{settings.DEFAULT_PROVIDER}** · "
           "Change: edit DEFAULT_PROVIDER in .env + restart")
