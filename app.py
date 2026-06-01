import streamlit as st
import os
import json
import tempfile
import pandas as pd
from fcv.parsers.fortran_parser import parse_fortran_file
from fcv.parsers.c_parser import parse_c_header
from fcv.engine.comparator import compare_interfaces
from fcv.engine.abi import run_abi_checks

# Set page config
st.set_page_config(
    page_title="FCValidator Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium CSS
st.markdown("""
    <style>
        /* Import Outfit or Inter font */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
        
        * {
            font-family: 'Outfit', sans-serif;
        }

        /* Gradient header */
        .title-container {
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            padding: 2.5rem;
            border-radius: 16px;
            color: white;
            margin-bottom: 2rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
            position: relative;
            overflow: hidden;
        }
        
        .title-container::after {
            content: '';
            position: absolute;
            top: -50%;
            left: -50%;
            width: 200%;
            height: 200%;
            background: radial-gradient(circle, rgba(255,255,255,0.1) 0%, rgba(255,255,255,0) 70%);
            pointer-events: none;
        }

        .title-text {
            font-size: 2.8rem;
            font-weight: 700;
            margin: 0;
            letter-spacing: -1px;
            display: flex;
            align-items: center;
            gap: 12px;
        }

        .subtitle-text {
            font-size: 1.1rem;
            opacity: 0.85;
            margin-top: 0.5rem;
            margin-bottom: 0;
            font-weight: 300;
        }

        /* Glassmorphism containers */
        .glass-card {
            background: rgba(255, 255, 255, 0.05);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px border rgba(255, 255, 255, 0.1);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
        }

        /* Custom metric badges */
        .metric-card {
            background: #1e1e24;
            border-left: 5px solid #2a5298;
            border-radius: 8px;
            padding: 1rem 1.5rem;
            box-shadow: 0 4px 15px rgba(0,0,0,0.05);
            display: flex;
            flex-direction: column;
            justify-content: center;
        }
        .metric-card.error {
            border-left-color: #ff4d4d;
        }
        .metric-card.warning {
            border-left-color: #ffaa00;
        }
        .metric-card.success {
            border-left-color: #00cc66;
        }
        .metric-title {
            font-size: 0.9rem;
            text-transform: uppercase;
            letter-spacing: 1px;
            opacity: 0.7;
            font-weight: 600;
        }
        .metric-value {
            font-size: 2rem;
            font-weight: 700;
            margin-top: 0.2rem;
        }

        /* Beautiful severity badges */
        .badge {
            display: inline-block;
            padding: 0.25rem 0.6rem;
            border-radius: 4px;
            font-weight: 600;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            text-align: center;
        }
        .badge-error {
            background-color: rgba(255, 77, 77, 0.15);
            color: #ff4d4d;
            border: 1px solid rgba(255, 77, 77, 0.3);
        }
        .badge-warning {
            background-color: rgba(255, 170, 0, 0.15);
            color: #ffaa00;
            border: 1px solid rgba(255, 170, 0, 0.3);
        }
        .badge-info {
            background-color: rgba(0, 153, 255, 0.15);
            color: #0099ff;
            border: 1px solid rgba(0, 153, 255, 0.3);
        }

        /* Mismatch row */
        .mismatch-item {
            background: rgba(255, 255, 255, 0.02);
            border: 1px solid rgba(255, 255, 255, 0.05);
            border-radius: 10px;
            padding: 1.25rem;
            margin-bottom: 1rem;
            transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
        }
        .mismatch-item:hover {
            transform: translateY(-2px);
            background: rgba(255, 255, 255, 0.04);
            border-color: rgba(255, 255, 255, 0.1);
            box-shadow: 0 8px 24px rgba(0,0,0,0.1);
        }

        .mismatch-header {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 0.5rem;
        }

        .mismatch-proc {
            font-size: 1.1rem;
            font-weight: 600;
            color: #eceff1;
        }
        .mismatch-category {
            font-size: 0.85rem;
            opacity: 0.6;
            background: rgba(255,255,255,0.08);
            padding: 2px 6px;
            border-radius: 4px;
        }
        .mismatch-msg {
            font-size: 0.95rem;
            color: #cfd8dc;
            line-height: 1.5;
        }
        
        .mismatch-details {
            margin-top: 0.75rem;
            padding-top: 0.75rem;
            border-top: 1px dashed rgba(255,255,255,0.06);
            display: flex;
            gap: 1.5rem;
            font-size: 0.85rem;
        }
        .mismatch-detail-box {
            background: rgba(0,0,0,0.15);
            padding: 6px 12px;
            border-radius: 6px;
            border: 1px solid rgba(255,255,255,0.03);
        }
        .mismatch-detail-label {
            opacity: 0.5;
            font-size: 0.75rem;
            text-transform: uppercase;
            font-weight: 600;
        }
        .mismatch-detail-val {
            font-family: monospace;
            color: #80cbc4;
        }
    </style>
""", unsafe_allow_html=True)

# Helper function to get list of hard test cases
def get_hard_cases():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    pairs_dir = os.path.join(base_dir, "fcv", "tests", "hard_pairs")
    if not os.path.exists(pairs_dir):
        return []
    
    cases = []
    for tc in sorted(os.listdir(pairs_dir)):
        tc_dir = os.path.join(pairs_dir, tc)
        if os.path.isdir(tc_dir):
            # Parse human friendly name
            clean_name = tc.replace("TC-", "").replace("_", " ")
            cases.append((clean_name, tc, tc_dir))
    return cases

# Header section
st.markdown("""
    <div class="title-container">
        <h1 class="title-text">🛡️ FCValidator</h1>
        <p class="subtitle-text">Fortran-C Cross-Language Interface Validator & ABI Checker</p>
    </div>
""", unsafe_allow_html=True)

# Cache hard cases
hard_cases = get_hard_cases()
case_options = ["Custom (Empty Inputs)"] + [c[0] for c in hard_cases]

# Sidebar panel
with st.sidebar:
    st.markdown("### ⚙️ Validation Settings")
    
    # Example loader
    selected_option = st.selectbox(
        "📂 Load Sample HPC Test Case",
        options=case_options,
        index=0
    )
    
    st.markdown("---")
    
    platform = st.selectbox(
        "💻 Target Platform Integer Model",
        options=["lp64", "ilp64"],
        index=0,
        help="lp64: 64-bit Unix default (int=4 bytes, long=8 bytes). ilp64: specialized HPC systems (int=8 bytes, long=8 bytes)."
    )
    
    severity_filter = st.selectbox(
        "⚠️ Minimum Severity Filter",
        options=["INFO", "WARNING", "ERROR"],
        index=1
    )
    
    use_flang = st.checkbox(
        "🔥 Use Experimental Flang Parser",
        value=False,
        help="Uses LLVM Flang compiler AST parser instead of regex parser (requires flang bin)."
    )
    
    st.markdown("---")
    st.markdown("""
        <div style="font-size: 0.85rem; opacity: 0.6; line-height: 1.4;">
            <b>About FCValidator</b><br>
            A lightweight, zero-compile ABI validator checking cross-language calling conventions, structures, struct alignments, array ranks, string terminations, and pointer details.
        </div>
    """, unsafe_allow_html=True)

# Load preloaded code if selectbox changes
f90_code = ""
h_code = ""
expected_mismatches_summary = ""

if selected_option != "Custom (Empty Inputs)":
    # Find matching case
    matched = [c for c in hard_cases if c[0] == selected_option]
    if matched:
        _, tc_folder, tc_dir = matched[0]
        
        f90_path = os.path.join(tc_dir, "interface.f90")
        h_path = os.path.join(tc_dir, "header.h")
        exp_path = os.path.join(tc_dir, "expected.json")
        
        if os.path.exists(f90_path):
            with open(f90_path, "r", encoding="utf-8") as f:
                f90_code = f.read()
        if os.path.exists(h_path):
            with open(h_path, "r", encoding="utf-8") as f:
                h_code = f.read()
        if os.path.exists(exp_path):
            try:
                with open(exp_path, "r", encoding="utf-8") as f:
                    expected_data = json.load(f)
                    expected_mismatches_summary = ", ".join([f"{e.get('severity')}: {e.get('raw_text')}" for e in expected_data if e.get('severity') != "NONE"])
                    if not expected_mismatches_summary:
                        expected_mismatches_summary = "None (Expected to compile/link cleanly)"
            except Exception:
                expected_mismatches_summary = "N/A"

# Core layout columns
col1, col2 = st.columns(2)

with col1:
    st.markdown("### 🟨 Fortran BIND(C) Interface")
    fortran_input = st.text_area(
        "Fortran Interface Code",
        value=f90_code if f90_code else "",
        placeholder="Paste your Fortran subroutine/function interface code here...",
        height=320,
        label_visibility="collapsed"
    )

with col2:
    st.markdown("### 🟦 C Header Interface")
    c_input = st.text_area(
        "C Header Code",
        value=h_code if h_code else "",
        placeholder="Paste your C header function declarations here...",
        height=320,
        label_visibility="collapsed"
    )

# Visual summary banner for selected test case
if selected_option != "Custom (Empty Inputs)" and expected_mismatches_summary:
    st.info(f"🎯 **HPC Case Goal:** {selected_option}\n\n**Expected ABI issue:** {expected_mismatches_summary}")

# Execute validation button
validate_btn = st.button("🚀 Verify Interface ABI Compliance", type="primary", use_container_width=True)

if validate_btn or (f90_code and h_code and selected_option != "Custom (Empty Inputs)"):
    if not fortran_input.strip() or not c_input.strip():
        st.warning("⚠️ Please provide both Fortran and C interface code to perform validation.")
    else:
        # Perform parser validation using temp files
        with tempfile.NamedTemporaryFile(suffix=".f90", mode="w", encoding="utf-8", delete=False) as f_temp:
            f_temp.write(fortran_input)
            f_temp_path = f_temp.name

        with tempfile.NamedTemporaryFile(suffix=".h", mode="w", encoding="utf-8", delete=False) as c_temp:
            c_temp.write(c_input)
            c_temp_path = c_temp.name

        mismatches = []
        parse_err = None
        
        try:
            # Parse Fortran
            if use_flang:
                try:
                    from fcv.parsers.flang_parser import parse_fortran_file_flang
                    f_procs = parse_fortran_file_flang(f_temp_path, platform)
                except Exception as ex:
                    parse_err = f"Failed to run Flang parser: {ex}. Make sure flang toolchain is installed."
                    f_procs = []
            else:
                f_procs = parse_fortran_file(f_temp_path, platform)
            
            # Parse C
            if not parse_err:
                c_procs = parse_c_header(c_temp_path, platform)
                
                if not f_procs:
                    parse_err = "No Fortran procedures were parsed. Verify BIND(C) or subroutine signature matches standard syntax."
                elif not c_procs:
                    parse_err = "No C functions were parsed. Verify C syntax is correct and Clang library is accessible."
                else:
                    # Run comparison and ABI checks
                    mismatches = compare_interfaces(f_procs, c_procs)
                    mismatches = run_abi_checks(f_procs, c_procs, mismatches)

        except Exception as e:
            parse_err = f"Validation Engine Error: {e}"
        finally:
            # Cleanup temp files
            if os.path.exists(f_temp_path):
                os.remove(f_temp_path)
            if os.path.exists(c_temp_path):
                os.remove(c_temp_path)

        st.markdown("---")
        st.markdown("## 🔍 Validation Results")

        if parse_err:
            st.error(f"❌ **Parsing Error Encountered:** {parse_err}")
        else:
            # Filter mismatches by severity
            sev_mapping = {"INFO": 1, "WARNING": 2, "ERROR": 3}
            min_sev = sev_mapping[severity_filter]
            
            filtered_mismatches = []
            err_count = 0
            warn_count = 0
            info_count = 0
            
            for m in mismatches:
                m_sev = m.severity.upper()
                if m_sev == "ERROR":
                    err_count += 1
                elif m_sev == "WARNING":
                    warn_count += 1
                else:
                    info_count += 1
                
                if sev_mapping.get(m_sev, 1) >= min_sev:
                    filtered_mismatches.append(m)

            # Metric Cards Display
            m1, m2, m3, m4 = st.columns(4)
            with m1:
                st.markdown(f"""
                    <div class="metric-card success">
                        <div class="metric-title">Procedures Checked</div>
                        <div class="metric-value">{len(f_procs)}</div>
                    </div>
                """, unsafe_allow_html=True)
            with m2:
                st.markdown(f"""
                    <div class="metric-card error">
                        <div class="metric-title">Errors</div>
                        <div class="metric-value">{err_count}</div>
                    </div>
                """, unsafe_allow_html=True)
            with m3:
                st.markdown(f"""
                    <div class="metric-card warning">
                        <div class="metric-title">Warnings</div>
                        <div class="metric-value">{warn_count}</div>
                    </div>
                """, unsafe_allow_html=True)
            with m4:
                st.markdown(f"""
                    <div class="metric-card">
                        <div class="metric-title">Infos</div>
                        <div class="metric-value">{info_count}</div>
                    </div>
                """, unsafe_allow_html=True)

            st.write("")

            # Main Result Section
            if not filtered_mismatches:
                if not mismatches:
                    st.success("🎉 **Success:** No mismatches found! The Fortran and C interfaces are fully ABI compatible.")
                else:
                    st.success(f"🎉 **Success:** No mismatches matching severity filter **{severity_filter}** or higher were found.")
            else:
                st.markdown(f"### Found {len(filtered_mismatches)} ABI Mismatches:")
                
                for idx, m in enumerate(filtered_mismatches):
                    badge_class = "badge-info"
                    if m.severity.upper() == "ERROR":
                        badge_class = "badge-error"
                    elif m.severity.upper() == "WARNING":
                        badge_class = "badge-warning"
                        
                    # Create detail indicators
                    detail_content = ""
                    if m.fortran_type or m.c_type:
                        detail_content = f"""
                            <div class="mismatch-details">
                                <div class="mismatch-detail-box">
                                    <div class="mismatch-detail-label">Fortran Representation</div>
                                    <div class="mismatch-detail-val">{m.fortran_type or 'N/A'}</div>
                                </div>
                                <div class="mismatch-detail-box">
                                    <div class="mismatch-detail-label">C Representation</div>
                                    <div class="mismatch-detail-val">{m.c_type or 'N/A'}</div>
                                </div>
                            </div>
                        """

                    st.markdown(f"""
                        <div class="mismatch-item">
                            <div class="mismatch-header">
                                <span class="badge {badge_class}">{m.severity}</span>
                                <span class="mismatch-proc">{m.proc_name}</span>
                                <span class="mismatch-category">{m.category}</span>
                            </div>
                            <div class="mismatch-msg">
                                {m.message}
                            </div>
                            {detail_content}
                        </div>
                    """, unsafe_allow_html=True)
