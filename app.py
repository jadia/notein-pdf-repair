import tempfile
from pathlib import Path
import streamlit as st

# Import the core logic from existing scripts
from fix_pdf_annotations import fix_annotations
from sync_pdf_navigation import sync_navigation

# --- Page Config ---
st.set_page_config(
    page_title="Notein PDF Repair Toolkit",
    page_icon="🔧",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# --- Custom Premium Sunset Boulevard Bright Theme ---
st.markdown("""
<style>
    /* Bright Theme Core Styles */
    .stApp {
        background-color: #fcfaf7; /* Warm soft cream sand background */
        color: #264653; /* Deep teal/charcoal for premium readability */
        font-family: 'Outfit', 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    
    /* Ensure ALL text in Streamlit is highly visible on the light background */
    .stApp p, .stApp span, .stApp label, .stApp li, .stApp div, .stApp th, .stApp td {
        color: #264653 !important; /* Deep charcoal text */
        font-weight: 500;
    }
    
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
        color: #264653 !important;
        font-weight: 700;
    }
    
    /* Header styling */
    h1 {
        font-size: 2.75rem !important;
        font-weight: 800 !important;
        background: linear-gradient(135deg, #e76f51 0%, #f4a261 50%, #2a9d8f 100%);
        -webkit-background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
        margin-bottom: 0.25rem !important;
        letter-spacing: -0.025em !important;
    }
    
    .subtitle {
        color: #4a6b6c !important; /* Muted contrast green-teal */
        font-size: 1.1rem;
        margin-bottom: 2rem;
        font-weight: 500;
    }
    
    /* Beautiful Premium Cards */
    .card {
        background: #ffffff;
        border: 1px solid rgba(231, 111, 81, 0.18);
        border-radius: 16px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 30px rgba(38, 70, 83, 0.04);
    }
    
    .card h3 {
        color: #e76f51 !important; /* Warm accent header */
        margin-top: 0;
        margin-bottom: 0.75rem;
        font-size: 1.3rem;
    }
    
    /* Elegant Tabs Overrides */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #f3eae1; /* Soft warm sand block */
        padding: 6px;
        border-radius: 12px;
        border-bottom: none !important;
        margin-bottom: 1.5rem;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 45px;
        padding: 0px 24px !important;
        background-color: transparent !important;
        border-radius: 8px !important;
        color: #5c7f8a !important; /* Contrast secondary tab text */
        font-weight: 700 !important;
        font-size: 0.95rem !important;
        border: none !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        color: #264653 !important;
        background-color: rgba(231, 111, 81, 0.06) !important;
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #e76f51 0%, #f4a261 100%) !important;
        color: #ffffff !important;
        border: none !important;
        box-shadow: 0 4px 12px rgba(231, 111, 81, 0.25) !important;
    }
    
    /* Active selected tab text color override to white */
    .stTabs [aria-selected="true"] span, .stTabs [aria-selected="true"] p, .stTabs [aria-selected="true"] div {
        color: #ffffff !important;
    }
    
    /* File uploader styling */
    .stFileUploader {
        border: 2px dashed rgba(231, 111, 81, 0.3) !important;
        border-radius: 12px !important;
        padding: 1.5rem !important;
        background-color: #ffffff !important;
        transition: all 0.3s ease !important;
        margin-bottom: 1rem !important;
    }
    
    .stFileUploader:hover {
        border-color: #e76f51 !important;
        background-color: rgba(244, 162, 97, 0.05) !important;
        box-shadow: 0 0 15px rgba(231, 111, 81, 0.08) !important;
    }
    
    /* Custom Toggle Switches and labels */
    .stCheckbox label span, .stCheckbox label p {
        color: #264653 !important;
        font-weight: 600 !important;
    }
    
    /* Action & Download Button Styling */
    .stButton > button, .stDownloadButton > button {
        background: linear-gradient(135deg, #e76f51 0%, #f4a261 100%) !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.6rem 1.5rem !important;
        font-weight: 700 !important;
        font-size: 1rem !important;
        width: 100% !important;
        box-shadow: 0 4px 14px rgba(231, 111, 81, 0.25) !important;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }
    
    /* Force white text on buttons */
    .stButton > button span, .stDownloadButton > button span, .stButton > button p, .stDownloadButton > button p {
        color: #ffffff !important;
    }
    
    .stButton > button:hover:not(:disabled), .stDownloadButton > button:hover:not(:disabled) {
        transform: translateY(-2px) !important;
        box-shadow: 0 6px 20px rgba(231, 111, 81, 0.35) !important;
        filter: brightness(1.05) !important;
    }
    
    .stButton > button:active:not(:disabled), .stDownloadButton > button:active:not(:disabled) {
        transform: translateY(0px) !important;
        box-shadow: 0 3px 10px rgba(231, 111, 81, 0.15) !important;
    }
    
    .stButton > button:disabled {
        background: #f1eae4 !important;
        color: #bfaea2 !important;
        box-shadow: none !important;
        cursor: not-allowed !important;
        border: 1px solid rgba(38, 70, 83, 0.05) !important;
    }
    .stButton > button:disabled span, .stButton > button:disabled p {
        color: #bfaea2 !important;
    }
    
    /* Metrics Custom Display */
    [data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
        color: #e76f51 !important; /* Burnt orange value */
    }
    
    [data-testid="stMetricLabel"] {
        font-size: 0.85rem !important;
        font-weight: 700 !important;
        color: #4a6b6c !important; /* Green-teal metric labels */
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    
    [data-testid="stMetric"] {
        background: #ffffff !important;
        padding: 0.75rem 1rem !important;
        border-radius: 12px !important;
        border-left: 4px solid #e76f51 !important;
        border: 1px solid rgba(231, 111, 81, 0.15);
        box-shadow: 0 4px 10px rgba(38, 70, 83, 0.03);
    }
    
    /* Banners & Info blocks styling */
    .stAlert {
        border-radius: 12px !important;
        background-color: #ffffff !important;
        border: 1px solid rgba(231, 111, 81, 0.2) !important;
    }
    
    /* Radio Option styling */
    .stRadio [data-testid="stWidgetLabel"] p, .stRadio label span {
        font-weight: 600 !important;
        color: #264653 !important;
        margin-bottom: 0.5rem !important;
    }
    
    /* Custom Info text styles */
    .info-label {
        font-size: 0.9rem;
        color: #3b5c66 !important; /* Warm readable teal */
        line-height: 1.5;
    }
</style>
""", unsafe_allow_html=True)

# --- Header Section ---
st.markdown("<h1>Notein PDF Repair Toolkit</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>Surgically restore Table of Contents, named destinations, and page labels while fixing hyperlink rendering bugs.</p>", unsafe_allow_html=True)

# Create two tabs
tab_fix, tab_sync = st.tabs(["🩹 Fix Annotations", "🔗 Sync Navigation"])

# ----------------------------------------------------
# TAB 1: FIX ANNOTATIONS
# ----------------------------------------------------
with tab_fix:
    st.markdown("""
    <div class='card'>
        <h3>🩹 Step 1: Fix Annotations & Borders</h3>
        <p class='info-label'>
            When Notein exports annotated PDFs, it introduces visible black boxes around hyperlinks in strict viewers 
            (like Adobe Acrobat) and forces internal links to zoom into individual words. This step zero-outs link borders, 
            removes override styles, and optionally normalizes zoom levels.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # File uploader for single PDF
    uploaded_file = st.file_uploader(
        "Upload Notein-exported PDF",
        type=["pdf"],
        key="fix_upload",
        help="Select the annotated PDF file exported from Notein.",
    )

    # Session state reset when file changes
    if uploaded_file is not None:
        file_signature = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.get("fix_last_file") != file_signature:
            # Clear previous run results
            for key in ["fix_stats", "fix_output_bytes", "fix_output_name", "fix_zoom_applied"]:
                st.session_state.pop(key, None)
            st.session_state["fix_last_file"] = file_signature

    # Options Expander
    with st.expander("⚙️ Processing Options", expanded=True):
        col_opt1, col_opt2 = st.columns([2, 1])
        with col_opt1:
            fix_zoom = st.toggle(
                "Fix Zoom Snap (Recommended)",
                value=True,
                help="Replaces hardcoded zoom magnification arrays with null. Clicking internal links will jump to the correct page while preserving your comfortable zoom level.",
            )
        with col_opt2:
            st.markdown("<p style='color: #818cf8; font-size: 0.85rem; font-weight: 600; text-align: right; margin-top: 4px;'>✓ Border Fix is Always Applied</p>", unsafe_allow_html=True)

    # Action Button
    st.write("") # Spacing
    process_btn = st.button(
        "🚀 Run Annotation Fix",
        key="fix_btn",
        disabled=(uploaded_file is None),
        use_container_width=True,
    )

    # Processing Logic
    if process_btn and uploaded_file is not None:
        with st.spinner("Surgically removing borders and correcting zoom snaps..."):
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    input_path = Path(tmpdir) / uploaded_file.name
                    input_path.write_bytes(uploaded_file.getvalue())

                    output_path = Path(tmpdir) / (input_path.stem + ".clean.pdf")

                    # Invoke core function
                    stats = fix_annotations(input_path, output_path, fix_zoom=fix_zoom)

                    # Save variables to session state
                    st.session_state["fix_stats"] = stats
                    st.session_state["fix_output_bytes"] = output_path.read_bytes()
                    st.session_state["fix_output_name"] = output_path.name
                    st.session_state["fix_zoom_applied"] = fix_zoom

            except Exception as e:
                st.error(f"❌ An error occurred while processing: {str(e)}")

    # Show Results if available in session state
    if "fix_stats" in st.session_state:
        stats = st.session_state["fix_stats"]
        st.write("")  # Spacing
        st.success("🎉 PDF annotations fixed successfully!")

        # Dynamic metric cards
        m_col1, m_col2, m_col3, m_col4 = st.columns(4)
        m_col1.metric("Pages Scanned", stats.get("pages_scanned", 0))
        m_col2.metric("Borders Fixed", stats.get("borders_fixed", 0))
        m_col3.metric("BS Dicts Removed", stats.get("bs_removed", 0))
        
        if st.session_state.get("fix_zoom_applied"):
            m_col4.metric("Zoom Nulled", stats.get("zoom_fixed", 0))
        else:
            m_col4.metric("Zoom Fix", "Skipped")

        with st.expander("📊 Detailed Diagnostics", expanded=False):
            st.markdown(f"""
            * **Pages with Links**: {stats.get("pages_with_links", 0)}
            * **Other Annotations Intact (Ink, Highlights, Stamps)**: {stats.get("other_annots_skipped", 0)}
            * **Parsing Errors Encountered**: {stats.get("errors", 0)}
            """)
            if stats.get("errors", 0) > 0:
                st.warning("⚠️ Some complex annotations could not be safely modified, but were left intact without breaking the file.")

        # Large Premium Download Button
        st.download_button(
            label="⬇️ Download Clean PDF File",
            data=st.session_state["fix_output_bytes"],
            file_name=st.session_state["fix_output_name"],
            mime="application/pdf",
            use_container_width=True,
        )

# ----------------------------------------------------
# TAB 2: SYNC NAVIGATION
# ----------------------------------------------------
with tab_sync:
    st.markdown("""
    <div class='card'>
        <h3>🔗 Step 2: Restore Navigation Structures</h3>
        <p class='info-label'>
            Notein's export drops the entire named destination lookup table, breaking internal hyperlinks in basic 
            viewers (like Google Drive). This step compares the annotated file against the <b>Original Clean PDF Book</b> 
            to transplant the TOC bookmark outlines, Roman/Arabic page labels, and named destinations.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Annotated PDF input option: Reuse Tab 1 output or upload a new one
    has_tab1_output = "fix_output_bytes" in st.session_state

    # Construct source options list
    source_options = ["📄 Upload a new annotated PDF file"]
    if has_tab1_output:
        source_options.insert(0, f"✅ Reuse processed file from Tab 1 ({st.session_state['fix_output_name']})")

    annotated_source = st.radio(
        "Select Annotated PDF Source",
        options=source_options,
        index=0,
        key="sync_source_radio",
        help="Choose whether to reuse the cleaned PDF generated from the 'Fix Annotations' tab, or upload a separate file.",
    )

    # Determine bytes and name based on source selection
    using_tab1_output = has_tab1_output and annotated_source.startswith("✅")
    annotated_bytes = None
    annotated_name = None

    if using_tab1_output:
        st.markdown(f"""
        <div style='background-color: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.3); padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1rem; font-size: 0.9rem;'>
            📎 Reusing processed file: <b>{st.session_state['fix_output_name']}</b> (size: {len(st.session_state['fix_output_bytes']) // 1024} KB)
        </div>
        """, unsafe_allow_html=True)
        annotated_bytes = st.session_state["fix_output_bytes"]
        annotated_name = st.session_state["fix_output_name"]
    else:
        annotated_upload = st.file_uploader(
            "📄 Upload Annotated PDF",
            type=["pdf"],
            key="sync_annotated",
            help="Upload the PDF to repair (which contains Notein drawings/annotations).",
        )
        if annotated_upload is not None:
            annotated_bytes = annotated_upload.getvalue()
            annotated_name = annotated_upload.name

    # Always show Original PDF Uploader
    original_file = st.file_uploader(
        "📕 Upload Original Clean PDF (Source Book)",
        type=["pdf"],
        key="sync_original",
        help="Upload the original unmodified PDF book. It must contain the clean Table of Contents and named destinations.",
    )

    # Clear sync state if file combinations change
    comb_signature = f"{annotated_name or ''}_{len(annotated_bytes) if annotated_bytes else 0}_{original_file.name if original_file else ''}_{original_file.size if original_file else 0}"
    if st.session_state.get("sync_last_combination") != comb_signature:
        for key in ["sync_stats", "sync_output_bytes", "sync_output_name"]:
            st.session_state.pop(key, None)
        st.session_state["sync_last_combination"] = comb_signature

    # Options Expander
    with st.expander("⚙️ Navigation Sync Options", expanded=True):
        col_sync1, col_sync2 = st.columns(2)
        with col_sync1:
            sync_outlines = st.toggle(
                "Sync Outline Bookmarks (TOC)",
                value=True,
                help="Copy the Table of Contents sidebar structure from the original PDF.",
            )
        with col_sync2:
            sync_names = st.toggle(
                "Sync Named Destinations (/Names/Dests)",
                value=True,
                help="Copy the lookup table that converts internal cross-reference IDs to page locations. Crucial for Google Drive compatibility.",
            )

        if not sync_outlines and not sync_names:
            st.warning("⚠️ You must enable at least one sync option to process navigation structures.")

    # Process Button
    has_annotated = annotated_bytes is not None
    has_original = original_file is not None
    at_least_one_sync = sync_outlines or sync_names

    st.write("") # Spacing
    sync_btn = st.button(
        "🚀 Run Navigation Sync",
        key="sync_btn",
        disabled=(not has_annotated or not has_original or not at_least_one_sync),
        use_container_width=True,
    )

    # Processing Logic
    if sync_btn and has_annotated and has_original and at_least_one_sync:
        with st.spinner("Transplanting navigation structures..."):
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    # Write annotated bytes (from session state or file uploader)
                    ann_path = Path(tmpdir) / (annotated_name or "annotated.pdf")
                    ann_path.write_bytes(annotated_bytes)

                    # Write original file
                    orig_path = Path(tmpdir) / ("original_" + original_file.name)
                    orig_path.write_bytes(original_file.getvalue())

                    # Calculate target path name
                    target_stem = ann_path.stem.replace(".clean", "")
                    output_path = Path(tmpdir) / (target_stem + ".synced.pdf")

                    # Invoke core navigation sync - catching page count mismatch gracefully
                    try:
                        stats = sync_navigation(
                            orig_path,
                            ann_path,
                            output_path,
                            sync_outlines=sync_outlines,
                            sync_names=sync_names,
                        )
                    except SystemExit:
                        st.error("❌ **Page Count Mismatch!** The original and annotated PDFs must have the exact same number of pages.")
                        st.stop()

                    # Save to session state
                    st.session_state["sync_stats"] = stats
                    st.session_state["sync_output_bytes"] = output_path.read_bytes()
                    st.session_state["sync_output_name"] = output_path.name

            except Exception as e:
                st.error(f"❌ An error occurred during sync: {str(e)}")

    # Show Results if available
    if "sync_stats" in st.session_state:
        stats = st.session_state["sync_stats"]
        st.write("") # Spacing
        st.success("🎉 Navigation synced and restored successfully!")

        # Dynamic metric cards
        s_col1, s_col2, s_col3, s_col4 = st.columns(4)
        s_col1.metric("Pages Synced", stats.get("page_count", 0))
        s_col2.metric("Named Dests", stats.get("named_dests_copied", 0))
        s_col3.metric("TOC Items", stats.get("outline_items_copied", 0))
        s_col4.metric("Page Labels", "✓ Restored" if stats.get("page_labels_copied") else "— None")

        if stats.get("errors", 0) > 0:
            st.warning(f"⚠️ {stats['errors']} non-critical navigation nodes could not be transplanted safely.")

        # Download Button
        st.download_button(
            label="⬇️ Download Synced & Restored PDF",
            data=st.session_state["sync_output_bytes"],
            file_name=st.session_state["sync_output_name"],
            mime="application/pdf",
            use_container_width=True,
        )

# --- Elegant Footer ---
st.divider()
st.markdown("""
<div style='text-align: center; opacity: 0.5; font-size: 0.8rem; padding: 1rem 0 2rem 0;'>
    Notein PDF Repair Toolkit · Developed by Nitish · MIT License<br/>
    Surgically processing annotations and TOC outlines locally without cloud uploads.
</div>
""", unsafe_allow_html=True)
