import os
import json
from collections import Counter
import streamlit as st
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import Literal
from google import genai
from google.genai import types

# Load GEMINI_API_KEY from .env file
load_dotenv()

st.set_page_config(
    page_title="Collaborative Project Management Workspace",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed",
)

STATE_FILE = "workspace_state.json"

DEFAULT_STAGES = [
    {"name": "To Do", "wip_limit": 0},        # 0 = Unlimited
    {"name": "In Progress", "wip_limit": 3},
    {"name": "Code Review", "wip_limit": 2},
    {"name": "Done", "wip_limit": 0},
]

# --- 1. Custom Warm Beige & Espresso Brown CSS Template ---
st.markdown(
    """
    <style>
    /* Clean page padding & modern typography */
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    /* Hero Banner: Rich Espresso to Warm Saddle Brown */
    .hero-banner {
        background: linear-gradient(135deg, #4A3222 0%, #8C6239 100%);
        padding: 1.4rem 1.8rem;
        border-radius: 14px;
        color: #FDFBF7;
        margin-bottom: 1.2rem;
        box-shadow: 0 4px 14px rgba(74, 50, 34, 0.22);
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 1.75rem;
        font-weight: 700;
        color: #FDFBF7;
    }
    .hero-banner p {
        margin: 0.3rem 0 0 0;
        font-size: 0.95rem;
        color: #F3E9DC;
    }
    /* Column Header Pill */
    .stage-header {
        padding: 0.65rem 0.9rem;
        border-radius: 10px;
        font-weight: 600;
        margin-bottom: 0.75rem;
        border: 1px solid #D5C4B1;
        color: #2C1E16;
    }
    .stage-ok { background-color: #EDE6D6; border-left: 4px solid #5C7A52; }
    .stage-warn { background-color: #F2E2C4; border-left: 4px solid #C87D28; }
    .stage-over { background-color: #F2D8D2; border-left: 4px solid #A63A2B; }
    .stage-neutral { background-color: #E8DDD0; border-left: 4px solid #6F4E37; }

    /* Priority Tag Pills (Earthy Tones) */
    .pill {
        display: inline-block;
        padding: 2px 9px;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-right: 6px;
    }
    .pill-High { background-color: #F3D5CE; color: #9E2A2B; }
    .pill-Medium { background-color: #F4E3C1; color: #9C5A14; }
    .pill-Low { background-color: #DFE8D7; color: #3D5A36; }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- 2. JSON File Persistence Helpers ---
def load_workspace() -> tuple[list[dict], list[dict]]:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            stages = data.get("stages")
            tasks = data.get("tasks", [])
            if isinstance(stages, list) and len(stages) >= 2 and isinstance(tasks, list):
                return stages, tasks
        except (json.JSONDecodeError, OSError):
            pass
    return [s.copy() for s in DEFAULT_STAGES], []

def save_workspace() -> None:
    payload = {
        "stages": st.session_state.stages,
        "tasks": st.session_state.tasks,
    }
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

# --- 3. Pydantic Schemas ---
class KanbanTask(BaseModel):
    title: str
    assignee: str
    priority: Literal["High", "Medium", "Low"]

class TaskBatch(BaseModel):
    tasks: list[KanbanTask]

# --- 4. Initialize Client & State ---
api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("GEMINI_API_KEY not found. Add it to your .env file and restart.")
    st.stop()

client = genai.Client(api_key=api_key)
MODEL_ID = "gemini-3.5-flash-lite"

if "stages" not in st.session_state or "tasks" not in st.session_state:
    saved_stages, saved_tasks = load_workspace()
    st.session_state.stages = saved_stages
    st.session_state.tasks = saved_tasks

def stage_names() -> list[str]:
    return [s["name"] for s in st.session_state.stages]

def tasks_in_stage(stage_name: str) -> list[tuple[int, dict]]:
    return [(i, t) for i, t in enumerate(st.session_state.tasks) if t["status"] == stage_name]

# --- 5. Hero Header & Top KPI Metrics ---
st.markdown(
    """
    <div class="hero-banner">
        <h1>🚀 Collaborative Project Management Workspace</h1>
        <p>AI-Assisted Agile Flow • Dynamic Workflow Stages • Real-Time WIP Bottleneck Control</p>
    </div>
    """,
    unsafe_allow_html=True,
)

total_tasks = len(st.session_state.tasks)
final_stage = st.session_state.stages[-1]["name"]
done_tasks = len(tasks_in_stage(final_stage))
completion_pct = int((done_tasks / total_tasks) * 100) if total_tasks > 0 else 0

overloaded_stages = []
for s in st.session_state.stages:
    cnt = len(tasks_in_stage(s["name"]))
    if s["wip_limit"] > 0 and cnt > s["wip_limit"]:
        overloaded_stages.append(f"{s['name']} ({cnt}/{s['wip_limit']})")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Work Items", total_tasks)
m2.metric(f"Completed ({final_stage})", f"{done_tasks} ({completion_pct}%)")
m3.metric("Workflow Stages", len(st.session_state.stages))
m4.metric(
    "WIP Bottlenecks",
    len(overloaded_stages),
    delta="Healthy Flow" if not overloaded_stages else "Over WIP Limit",
    delta_color="normal" if not overloaded_stages else "inverse",
)

if overloaded_stages:
    st.error(
        "🚨 **WIP Limit Exceeded:** "
        + ", ".join(overloaded_stages)
        + " — resolve active cards before pulling new work."
    )

# --- 6. Top Tab Navigation ---
tab_board, tab_ai, tab_insights, tab_config = st.tabs(
    [
        "📌 Kanban Board",
        "🤖 AI Sprint & Meeting Studio",
        "📊 Executive Insights",
        "⚙️ Workflow & WIP Config",
    ]
)

# ==============================================================================
# TAB 1: KANBAN BOARD
# ==============================================================================
with tab_board:
    # Quick Manual Task Creator Bar
    with st.expander("➕ Quick Add Task Card", expanded=False):
        qc1, qc2, qc3, qc4 = st.columns([4, 2, 2, 2])
        with qc1:
            q_title = st.text_input("Task Title", placeholder="e.g., Integrate payment webhook")
        with qc2:
            q_assignee = st.text_input("Assignee", value="Team Member")
        with qc3:
            q_priority = st.selectbox("Priority", ["High", "Medium", "Low"])
        with qc4:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Add Card", use_container_width=True):
                if q_title.strip():
                    st.session_state.tasks.append(
                        {
                            "title": q_title.strip(),
                            "assignee": q_assignee.strip() or "Unassigned",
                            "priority": q_priority,
                            "status": st.session_state.stages[0]["name"],
                        }
                    )
                    save_workspace()
                    st.rerun()

    cols = st.columns(len(st.session_state.stages))
    all_stage_names = stage_names()

    for col_idx, stage in enumerate(st.session_state.stages):
        s_name = stage["name"]
        wip_limit = stage["wip_limit"]
        stage_items = tasks_in_stage(s_name)
        count = len(stage_items)

        with cols[col_idx]:
            if wip_limit == 0:
                css_class = "stage-neutral"
                cap_label = f"{count} cards • Unlimited WIP"
            elif count > wip_limit:
                css_class = "stage-over"
                cap_label = f"{count}/{wip_limit} WIP • ⚠️ OVERLOAD"
            elif count == wip_limit:
                css_class = "stage-warn"
                cap_label = f"{count}/{wip_limit} WIP • At Capacity"
            else:
                css_class = "stage-ok"
                cap_label = f"{count}/{wip_limit} WIP • {wip_limit - count} free"

            st.markdown(
                f"""
                <div class="stage-header {css_class}">
                    <div style="font-size:1.05rem;">{s_name}</div>
                    <div style="font-size:0.78rem; opacity:0.85;">{cap_label}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if not stage_items:
                st.caption("No cards in this stage.")
            else:
                for task_idx, task in stage_items:
                    with st.container(border=True):
                        st.markdown(f"**{task['title']}**")
                        st.markdown(
                            f"<span class='pill pill-{task['priority']}'>{task['priority']}</span>"
                            f"<span style='font-size:0.82rem; opacity:0.85;'>👤 {task['assignee']}</span>",
                            unsafe_allow_html=True,
                        )

                        option_labels = []
                        for target in st.session_state.stages:
                            t_name = target["name"]
                            t_limit = target["wip_limit"]
                            t_count = len(tasks_in_stage(t_name))
                            if t_name != s_name and t_limit > 0 and t_count >= t_limit:
                                option_labels.append(f"{t_name} (Full {t_count}/{t_limit})")
                            else:
                                option_labels.append(t_name)

                        c_move, c_del = st.columns([5, 1])
                        with c_move:
                            current_pos = all_stage_names.index(task["status"])
                            selected_label = st.selectbox(
                                "Move",
                                option_labels,
                                index=current_pos,
                                key=f"move_{task_idx}",
                                label_visibility="collapsed",
                            )
                            chosen_stage = all_stage_names[option_labels.index(selected_label)]
                            if chosen_stage != task["status"]:
                                st.session_state.tasks[task_idx]["status"] = chosen_stage
                                save_workspace()
                                st.rerun()
                        with c_del:
                            if st.button("🗑️", key=f"del_task_{task_idx}", help="Delete card"):
                                st.session_state.tasks.pop(task_idx)
                                save_workspace()
                                st.rerun()

# ==============================================================================
# TAB 2: AI SPRINT & MEETING STUDIO
# ==============================================================================
with tab_ai:
    ai_col1, ai_col2 = st.columns(2)

    with ai_col1:
        with st.container(border=True):
            st.subheader("🎯 AI Sprint Planner")
            st.caption("Decompose a high-level feature or project goal into structured Kanban cards.")
            sprint_goal = st.text_area(
                "Project Goal",
                placeholder="e.g., Build a campus event registration portal with QR passes and live leaderboard",
                height=130,
            )
            if st.button("Generate Sprint Tasks", type="primary", use_container_width=True):
                if sprint_goal.strip():
                    with st.spinner("Generating structured sprint backlog..."):
                        try:
                            prompt = (
                                "You are an Agile Project Manager. Decompose the following project goal "
                                "into 4 to 6 concrete, actionable sprint tasks. Assign realistic roles "
                                "(e.g., Frontend Dev, Backend Dev, QA Engineer) and priorities.\n\n"
                                f"Goal: {sprint_goal}"
                            )
                            response = client.models.generate_content(
                                model=MODEL_ID,
                                contents=prompt,
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    response_schema=TaskBatch,
                                ),
                            )
                            batch = TaskBatch.model_validate_json(response.text)
                            entry_stage = st.session_state.stages[0]["name"]
                            for task in batch.tasks:
                                item = task.model_dump()
                                item["status"] = entry_stage
                                st.session_state.tasks.append(item)
                            save_workspace()
                            st.success(f"Added {len(batch.tasks)} tasks to '{entry_stage}'! Switch to the Kanban Board tab to view.")
                        except Exception as e:
                            st.error(f"AI generation failed: {e}")
                else:
                    st.warning("Enter a project goal first.")

    with ai_col2:
        with st.container(border=True):
            st.subheader("📝 Meeting-to-Tasks Extractor")
            st.caption("Paste raw standup notes or meeting transcripts to extract owners & priorities.")
            transcript = st.text_area(
                "Meeting Transcript",
                placeholder="e.g., Riya will finalize the UI mockups by Wednesday. Aman needs to fix the login API timeout urgently.",
                height=130,
            )
            if st.button("Extract Action Items", type="primary", use_container_width=True):
                if transcript.strip():
                    with st.spinner("Extracting action items..."):
                        try:
                            prompt = (
                                "Extract every actionable task from this meeting transcript. "
                                "Identify the assignee (use 'Unassigned' if unclear) and infer priority "
                                "(High, Medium, or Low).\n\n"
                                f"Transcript:\n{transcript}"
                            )
                            response = client.models.generate_content(
                                model=MODEL_ID,
                                contents=prompt,
                                config=types.GenerateContentConfig(
                                    response_mime_type="application/json",
                                    response_schema=TaskBatch,
                                ),
                            )
                            batch = TaskBatch.model_validate_json(response.text)
                            entry_stage = st.session_state.stages[0]["name"]
                            for task in batch.tasks:
                                item = task.model_dump()
                                item["status"] = entry_stage
                                st.session_state.tasks.append(item)
                            save_workspace()
                            st.success(f"Extracted {len(batch.tasks)} action item(s) into '{entry_stage}'!")
                        except Exception as e:
                            st.error(f"Extraction failed: {e}")
                else:
                    st.warning("Paste meeting notes first.")

# ==============================================================================
# TAB 3: EXECUTIVE INSIGHTS
# ==============================================================================
with tab_insights:
    in_col1, in_col2 = st.columns([1, 2])

    with in_col1:
        with st.container(border=True):
            st.subheader("👥 Workload Distribution")
            if not st.session_state.tasks:
                st.caption("No tasks on board yet.")
            else:
                assignee_counts = Counter(t["assignee"] for t in st.session_state.tasks)
                for person, count in assignee_counts.most_common():
                    st.write(f"**{person}** — {count} task(s)")
                    st.progress(min(count / max(total_tasks, 1), 1.0))

    with in_col2:
        with st.container(border=True):
            st.subheader("🤖 AI Executive Status Summarizer")
            st.caption("Generates an executive brief analyzing flow velocity, WIP bottlenecks, and risks.")
            if st.button("Generate Executive Status Report", type="primary"):
                if not st.session_state.tasks:
                    st.warning("Add tasks to the board before generating a status report.")
                else:
                    with st.spinner("Analyzing board state and WIP bottlenecks..."):
                        try:
                            workspace_snapshot = {
                                "workflow_stages": st.session_state.stages,
                                "tasks": st.session_state.tasks,
                            }
                            summary_prompt = (
                                "You are an Agile Delivery Lead writing an executive status report based on "
                                "the team's custom Kanban workflow stages, WIP limits, and task cards below. "
                                "Provide:\n"
                                "1. Overall Flow & Completion Health\n"
                                "2. WIP Limit & Bottleneck Analysis (explicitly flag any stage at or above its WIP limit)\n"
                                "3. High-Priority Action Items & Blockers\n"
                                "4. Concrete Flow-Optimization Recommendations\n\n"
                                f"Workspace State (JSON):\n{json.dumps(workspace_snapshot, indent=2)}"
                            )
                            summary_resp = client.models.generate_content(
                                model=MODEL_ID,
                                contents=summary_prompt,
                            )
                            st.markdown(summary_resp.text)
                        except Exception as e:
                            st.error(f"Could not generate report: {e}")

# ==============================================================================
# TAB 4: WORKFLOW & WIP CONFIGURATION
# ==============================================================================
with tab_config:
    cfg1, cfg2 = st.columns(2)

    with cfg1:
        with st.container(border=True):
            st.subheader("🗂️ Workflow Stage & WIP Editor")
            for idx, stage in enumerate(st.session_state.stages):
                c1, c2, c3 = st.columns([4, 2, 1])
                with c1:
                    updated_name = st.text_input(
                        "Stage Name",
                        value=stage["name"],
                        key=f"stage_name_{idx}",
                        label_visibility="collapsed",
                    )
                    if updated_name.strip() and updated_name.strip() != stage["name"]:
                        old_name = stage["name"]
                        st.session_state.stages[idx]["name"] = updated_name.strip()
                        for t in st.session_state.tasks:
                            if t["status"] == old_name:
                                t["status"] = updated_name.strip()
                        save_workspace()
                        st.rerun()
                with c2:
                    updated_wip = st.number_input(
                        "WIP",
                        min_value=0,
                        max_value=50,
                        value=int(stage["wip_limit"]),
                        key=f"stage_wip_{idx}",
                        label_visibility="collapsed",
                        help="0 = Unlimited",
                    )
                    if int(updated_wip) != stage["wip_limit"]:
                        st.session_state.stages[idx]["wip_limit"] = int(updated_wip)
                        save_workspace()
                        st.rerun()
                with c3:
                    if len(st.session_state.stages) > 2:
                        if st.button("✕", key=f"del_stage_{idx}", help="Remove stage"):
                            removed = st.session_state.stages.pop(idx)["name"]
                            fallback = st.session_state.stages[0]["name"]
                            for t in st.session_state.tasks:
                                if t["status"] == removed:
                                    t["status"] = fallback
                            save_workspace()
                            st.rerun()

            st.divider()
            ac1, ac2, ac3 = st.columns([4, 2, 2])
            with ac1:
                new_col_name = st.text_input("New Stage Name", placeholder="e.g., QA Testing", label_visibility="collapsed")
            with ac2:
                new_col_wip = st.number_input("New WIP", min_value=0, max_value=50, value=2, label_visibility="collapsed")
            with ac3:
                if st.button("Add Stage", use_container_width=True):
                    clean_name = new_col_name.strip()
                    if clean_name and clean_name not in stage_names():
                        if st.session_state.stages and st.session_state.stages[-1]["name"].lower() == "done":
                            st.session_state.stages.insert(-1, {"name": clean_name, "wip_limit": int(new_col_wip)})
                        else:
                            st.session_state.stages.append({"name": clean_name, "wip_limit": int(new_col_wip)})
                        save_workspace()
                        st.rerun()

    with cfg2:
        with st.container(border=True):
            st.subheader("📐 Process Templates & Storage")
            preset = st.selectbox(
                "Apply Workflow Template",
                [
                    "Software Dev (4-Stage)",
                    "Simple Kanban (3-Stage)",
                    "Product & QA Flow (5-Stage)",
                ],
            )
            if st.button("Apply Selected Template", use_container_width=True):
                if preset == "Software Dev (4-Stage)":
                    st.session_state.stages = [
                        {"name": "To Do", "wip_limit": 0},
                        {"name": "In Progress", "wip_limit": 3},
                        {"name": "Code Review", "wip_limit": 2},
                        {"name": "Done", "wip_limit": 0},
                    ]
                elif preset == "Simple Kanban (3-Stage)":
                    st.session_state.stages = [
                        {"name": "To Do", "wip_limit": 0},
                        {"name": "In Progress", "wip_limit": 2},
                        {"name": "Done", "wip_limit": 0},
                    ]
                elif preset == "Product & QA Flow (5-Stage)":
                    st.session_state.stages = [
                        {"name": "Backlog", "wip_limit": 0},
                        {"name": "In Progress", "wip_limit": 3},
                        {"name": "QA Testing", "wip_limit": 2},
                        {"name": "Blocked", "wip_limit": 1},
                        {"name": "Done", "wip_limit": 0},
                    ]
                valid = stage_names()
                for t in st.session_state.tasks:
                    if t["status"] not in valid:
                        t["status"] = valid[0]
                save_workspace()
                st.rerun()

            st.divider()
            st.download_button(
                label="💾 Download JSON Backup",
                data=json.dumps({"stages": st.session_state.stages, "tasks": st.session_state.tasks}, indent=2),
                file_name="workspace_backup.json",
                mime="application/json",
                use_container_width=True,
            )

            b1, b2 = st.columns(2)
            with b1:
                if st.button("Clear All Tasks", use_container_width=True):
                    st.session_state.tasks = []
                    save_workspace()
                    st.rerun()
            with b2:
                if st.button("Reset Everything", use_container_width=True):
                    st.session_state.stages = [s.copy() for s in DEFAULT_STAGES]
                    st.session_state.tasks = []
                    save_workspace()
                    st.rerun()