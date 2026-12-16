
import streamlit as st
import requests
import pandas as pd
import json

BASE = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Argus-ID",
    page_icon="🛡️",
    layout="wide"
)


def get_data(endpoint):
    response = requests.get(
        BASE + endpoint,
        timeout=15
    )
    response.raise_for_status()
    return response.json()


def search_video(original_id):
    with st.spinner("Searching for this video only…"):
        try:
            response = requests.post(
                f"{BASE}/originals/{original_id}/search", timeout=600
            )
            if not response.ok:
                st.warning(response.json().get("detail", "Search failed."))
                return
            data = response.json()
        except (requests.RequestException, ValueError):
            st.warning("Could not confirm search completion. Check Search Discovery.")
            return

    if data["error_count"]:
        if not data["successful_queries"]:
            st.error("All search queries failed. Check the API key and connection.")
            return
        st.warning(f'{data["error_count"]} search or thumbnail errors occurred.')
    st.success(
        f'Found {data["found"]} links, including {data["new_results"]} new ones. '
        "Open Search Discovery to review results."
    )


st.sidebar.title("🛡️ ARGUS-ID")
st.sidebar.caption("Intelligent Video Monitoring")

page = st.sidebar.radio(
    "Navigation",
            [
                "Overview",
                "Register Video",
                "Search Discovery",
                "Candidate Verification",
                "Monitoring Sources",
                "Monitoring Activity",
                "Detection Cases",
                "Notifications"
            ]
)

try:
    alert_summary = get_data("/alerts/summary")

    st.sidebar.metric(
        "Unread Notifications",
        alert_summary["unread"]
    )

except requests.RequestException:
    st.sidebar.caption(
        "Notification service unavailable"
    )


try:

    if page == "Overview":

        st.title("Monitoring Dashboard")
        st.caption("Argus-ID system overview")

        summary = get_data("/monitoring/summary")

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Registered Videos",
            summary["registered_originals"]
        )

        c2.metric(
            "Search Results",
            summary["search_results"]
        )

        c3.metric(
            "Detection Cases",
            summary["detection_cases"]
        )

        c4.metric(
            "Pending Reviews",
            summary["pending_reviews"]
        )

        st.success("Backend API connected")

        st.subheader("Registered Videos")

        st.dataframe(
            get_data("/originals"),
            use_container_width=True
        )

        st.subheader("Recent Detection Cases")

        cases = get_data("/cases")

        if cases:
            df = pd.DataFrame(cases)

            st.dataframe(
                df[
                    [
                        "id",
                        "source",
                        "score",
                        "coverage",
                        "status"
                    ]
                ],
                use_container_width=True
            )
        else:
            st.info("No detection cases available")


    elif page == "Register Video":

        st.title("Register Original Video")

        st.caption(
            "Register owned or licensed content "
            "for intelligent video monitoring."
        )

        title = st.text_input(
            "Video title *"
        )

        creator = st.text_input(
            "Creator / Copyright owner"
        )

        original_url = st.text_input(
            "Original Source URL",
            placeholder="https://www.youtube.com/watch?v=..."
        )

        st.caption(
            "Optional: Register the known original upload URL "
            "to distinguish it from other discovered sources."
        )

        description = st.text_area(
            "Video description",
            placeholder="Describe what happens in the video"
        )

        keywords = st.text_input(
            "Search keywords",
            placeholder="sunset, skyline, timelapse"
        )

        st.caption(
            "Separate keywords using commas. "
            "Metadata improves search discovery."
        )

        video = st.file_uploader(
            "Upload an owned or licensed video",
            type=["mp4", "avi", "mov", "mkv"]
        )

        if video is not None:
            st.video(video)

        search_after_upload = st.checkbox(
            "Search only this video after registration",
            value=False,
            help="Uses Serper credits and sends search terms to Serper.",
        )

        if st.button("Register Video", type="primary"):

            if not title.strip() or video is None:

                st.warning(
                    "Enter title and upload video"
                )

            elif video.size > 200 * 1024 * 1024:

                st.error("Video exceeds 200 MiB limit")

            else:

                with st.spinner(
                    "Generating fingerprints and saving metadata..."
                ):

                    metadata = {"title": title.strip()}

                    for key, value in {
                        "description": description,
                        "keywords": keywords,
                        "creator": creator,
                        "original_url": original_url
                    }.items():

                        if value.strip():
                            metadata[key] = value.strip()

                    response = requests.post(
                        BASE + "/originals",
                        data=metadata,
                        files={
                            "file": (
                                video.name,
                                video.getvalue()
                            )
                        },
                        timeout=600
                    )

                    response.raise_for_status()

                    result = response.json()

                    st.success(
                        "Video registered successfully"
                    )

                    c1, c2, c3 = st.columns(3)

                    c1.metric(
                        "Original ID",
                        result["id"]
                    )

                    c2.metric(
                        "Duration",
                        f"{result['duration']:.2f} s"
                    )

                    c3.metric(
                        "Fingerprint Version",
                        result["fp_version"]
                    )

                    with st.expander("Registration Details"):
                        st.json(result)

                    if search_after_upload:
                        search_video(result["id"])

        st.subheader("Registered Originals")

        originals = get_data("/originals")

        if originals:

            df = pd.DataFrame(originals)

            st.dataframe(
                df[
                    [
                        "id",
                        "title",
                        "creator",
                        "description",
                        "keywords",
                        "duration",
                        "fp_version",
                        "original_url"
                    ]
                ],
                use_container_width=True,
                hide_index=True
            )

        else:
            st.info("No registered videos")

    
    elif page == "Search Discovery":

        st.title("Intelligent Search Discovery")

        st.caption(
            "Metadata discovery and adaptive visual matching"
        )

        choices = {row["id"]: row["title"] for row in get_data("/originals")}
        if choices:
            selected = st.selectbox(
                "Video to search",
                list(choices),
                format_func=lambda key: f"{choices[key]} (ID {key})",
            )
            if st.button("Search this video only", help="Uses Serper credits"):
                search_video(selected)

        results = get_data("/search/results")
        summary = get_data("/search/summary")

        st.info(
            "Discovery scores prioritize candidates for review. "
            "They do not establish copyright infringement."
        )

        c1, c2, c3, c4, c5 = st.columns(5)

        c1.metric(
            "Total Discoveries",
            summary["total_discoveries"]
        )

        c2.metric(
            "Known Originals",
            summary["known_originals"]
        )

        c3.metric(
            "Hybrid Candidates",
            summary["hybrid_candidates"]
        )

        c4.metric(
            "Text Only",
            summary["text_only_candidates"]
        )

        c5.metric(
            "High Relevance",
            summary["high_relevance_candidates"]
        )

        if results:

            df = pd.DataFrame(results)

            defaults = {
                "original_title": "",
                "title": "",
                "url": "",
                "source_type": "unknown",
                "description": "",
                "channel": "",
                "thumbnail_url": "",
                "text_score": 0,
                "visual_score": None,
                "hybrid_score": 0,
                "status": "review pending",
                "known_original": False,
                "scoring_method": "text only",
                "discovered_at": "",
                "last_seen": ""
            }

            for column, default in defaults.items():

                if column not in df.columns:
                    df[column] = default

                elif default is not None:
                    df[column] = df[column].fillna(default)

            for column in [
                "text_score",
                "visual_score",
                "hybrid_score"
            ]:

                df[column] = pd.to_numeric(
                    df[column],
                    errors="coerce"
                )

            st.subheader("Filter Discoveries")

            c1, c2, c3 = st.columns(3)

            with c1:

                selected = st.selectbox(
                    "Registered video",
                    ["All"] + sorted(
                        df["original_title"]
                        .dropna()
                        .unique()
                        .tolist()
                    )
                )

            with c2:

                source = st.selectbox(
                    "Source type",
                    ["All"] + sorted(
                        df["source_type"]
                        .unique()
                        .tolist()
                    )
                )

            with c3:

                keyword = st.text_input(
                    "Search within discoveries"
                )

            if selected != "All":

                df = df[
                    df["original_title"] == selected
                ]

            if source != "All":

                df = df[
                    df["source_type"] == source
                ]

            if keyword:

                df = df[
                    df["title"].str.contains(
                        keyword,
                        case=False,
                        regex=False
                    )
                    |
                    df["description"].str.contains(
                        keyword,
                        case=False,
                        regex=False
                    )
                ]

            minimum_score = st.slider(
                "Minimum ranking score",
                0,
                100,
                0
            )

            known = df[
                df["known_original"] == True
            ].copy()

            candidates = df[
                df["known_original"] != True
            ].copy()

            hybrid = candidates[
                candidates["visual_score"].notna()
            ].copy()

            text_only = candidates[
                candidates["visual_score"].isna()
            ].copy()

            hybrid = hybrid[
                hybrid["hybrid_score"] >= minimum_score
            ]

            text_only = text_only[
                text_only["text_score"] >= minimum_score
            ]

            hybrid = hybrid.sort_values(
                "hybrid_score",
                ascending=False
            )

            text_only = text_only.sort_values(
                "text_score",
                ascending=False
            )

            columns = [
                "original_title",
                "title",
                "channel",
                "thumbnail_url",
                "url",
                "source_type",
                "text_score",
                "visual_score",
                "hybrid_score",
                "status",
                "last_seen"
            ]

            column_config = {

                "thumbnail_url":
                    st.column_config.ImageColumn(
                        "Thumbnail",
                        width="small"
                    ),

                "url":
                    st.column_config.LinkColumn(
                        "Source URL"
                    ),

                "text_score":
                    st.column_config.ProgressColumn(
                        "Text Score",
                        min_value=0,
                        max_value=100,
                        format="%.1f"
                    ),

                "visual_score":
                    st.column_config.ProgressColumn(
                        "Visual Score",
                        min_value=0,
                        max_value=100,
                        format="%.1f"
                    ),

                "hybrid_score":
                    st.column_config.ProgressColumn(
                        "Hybrid Score",
                        min_value=0,
                        max_value=100,
                        format="%.1f"
                    )
            }

            tab1, tab2, tab3, tab4 = st.tabs([
                f"Known Originals ({len(known)})",
                f"Hybrid Candidates ({len(hybrid)})",
                f"Text Only ({len(text_only)})",
                "Verified Content Matches"
            ])

            with tab1:

                st.success(
                    "Recognized original sources are "
                    "excluded from suspected-copy candidates."
                )

                if known.empty:

                    st.info(
                        "No known original sources discovered"
                    )

                else:

                    st.dataframe(
                        known[columns],
                        column_config=column_config,
                        use_container_width=True,
                        hide_index=True,
                        row_height=85
                    )

            with tab2:

                st.caption(
                    "Ranking uses 30% metadata and "
                    "70% adaptive visual similarity."
                )

                if hybrid.empty:

                    st.info(
                        "No matching hybrid candidates"
                    )

                else:

                    st.dataframe(
                        hybrid[columns],
                        column_config=column_config,
                        use_container_width=True,
                        hide_index=True,
                        row_height=85
                    )

                    st.download_button(
                        "Export Hybrid Candidates",
                        hybrid.to_csv(index=False),
                        file_name="hybrid_candidates.csv",
                        mime="text/csv"
                    )

            with tab3:

                st.warning(
                    "Visual verification is unavailable. "
                    "These results are ranked using metadata only."
                )

                if text_only.empty:

                    st.info(
                        "No matching text-only candidates"
                    )

                else:

                    text_columns = [
                        "original_title",
                        "title",
                        "url",
                        "source_type",
                        "text_score",
                        "status",
                        "last_seen"
                    ]

                    st.dataframe(
                        text_only[text_columns],
                        column_config={
                            "url": column_config["url"],
                            "text_score":
                                column_config["text_score"]
                        },
                        use_container_width=True,
                        hide_index=True
                    )

                    st.download_button(
                        "Export Text Discoveries",
                        text_only.to_csv(index=False),
                        file_name="text_discoveries.csv",
                        mime="text/csv"
                    )

            with tab4:

                st.caption(
                    "Full-video fingerprint matches from "
                    "authorized monitoring sources. "
                    "These are separate from search discoveries."
                )

                cases = get_data("/cases")

                if cases:

                    case_df = pd.DataFrame(cases)

                    case_df["similarity_percent"] = (
                        case_df["score"] * 100
                    )

                    case_df["coverage_percent"] = (
                        case_df["coverage"] * 100
                    )

                    st.dataframe(
                        case_df[
                            [
                                "id",
                                "source",
                                "similarity_percent",
                                "coverage_percent",
                                "status"
                            ]
                        ],
                        use_container_width=True,
                        hide_index=True
                    )

                    st.caption(
                        "Open Detection Cases for evidence "
                        "and authorization review."
                    )

                else:

                    st.info(
                        "No full-video matches recorded"
                    )

            st.divider()

            export_df = pd.concat(
                [known, hybrid, text_only],
                ignore_index=True
            )

            st.download_button(
                "Export All Filtered Discoveries",
                export_df.to_csv(index=False),
                file_name="all_discoveries.csv",
                mime="text/csv"
            )

        else:

            st.info("No search results available")


    elif page == "Candidate Verification":

        st.title("Candidate Verification")

        st.caption(
            "Intelligent candidate classification "
            "and verification eligibility"
        )

        results = get_data(
            "/verification/candidates"
        )

        st.info(
            "Discovery scores indicate similarity, "
            "not confirmed copyright infringement."
        )

        if results:

            df = pd.DataFrame(results)

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Total Discoveries",
                len(df)
            )

            c2.metric(
                "High Priority",
                int((
                    df["verification_priority"]
                    == "high"
                ).sum())
            )

            c3.metric(
                "Eligible",
                int((
                    df["verification_status"]
                    == "Eligible for verification"
                ).sum())
            )

            c4.metric(
                "Manual Review",
                int((
                    df["verification_status"]
                    == "Manual review"
                ).sum())
            )

            st.subheader("Candidate Classification")

            st.bar_chart(
                df["verification_type"].value_counts()
            )

            st.subheader("Priority Distribution")

            st.bar_chart(
                df["verification_priority"].value_counts()
            )

            st.divider()

            st.subheader("Filter Candidates")

            c1, c2, c3 = st.columns(3)

            with c1:

                priority = st.selectbox(
                    "Priority",
                    [
                        "All",
                        "high",
                        "medium",
                        "low",
                        "text only",
                        "excluded"
                    ]
                )

            with c2:

                category = st.selectbox(
                    "Verification Type",
                    ["All"] + sorted(
                        df["verification_type"]
                        .unique()
                        .tolist()
                    )
                )

            with c3:

                status = st.selectbox(
                    "Verification Status",
                    ["All"] + sorted(
                        df["verification_status"]
                        .unique()
                        .tolist()
                    )
                )

            filtered = df.copy()

            if priority != "All":

                filtered = filtered[
                    filtered["verification_priority"]
                    == priority
                ]

            if category != "All":

                filtered = filtered[
                    filtered["verification_type"]
                    == category
                ]

            if status != "All":

                filtered = filtered[
                    filtered["verification_status"]
                    == status
                ]

            priority_order = {
                "high": 0,
                "medium": 1,
                "low": 2,
                "text only": 3,
                "excluded": 4
            }

            filtered["priority_rank"] = (
                filtered["verification_priority"]
                .map(priority_order)
            )

            filtered = filtered.sort_values(
                ["priority_rank", "hybrid_score"],
                ascending=[True, False]
            )

            st.subheader(
                f"Candidates ({len(filtered)})"
            )

            columns = [
                "title",
                "url",
                "visual_score",
                "hybrid_score",
                "verification_type",
                "verification_priority",
                "verification_status"
            ]

            st.dataframe(
                filtered[columns],
                column_config={
                    "url":
                        st.column_config.LinkColumn(
                            "Source URL"
                        ),
                    "visual_score":
                        st.column_config.ProgressColumn(
                            "Visual Score",
                            min_value=0,
                            max_value=100,
                            format="%.2f"
                        ),
                    "hybrid_score":
                        st.column_config.ProgressColumn(
                            "Hybrid Score",
                            min_value=0,
                            max_value=100,
                            format="%.2f"
                        )
                },
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Export Verification Candidates",
                filtered[columns].to_csv(index=False),
                file_name="verification_candidates.csv",
                mime="text/csv"
            )

        else:

            st.info("No candidates available")


        st.divider()

        st.header("Fingerprint Verification Results")

        st.info(
            "These are the latest recorded fingerprint "
            "comparisons from monitoring history. "
            "A content match does not establish "
            "copyright infringement."
        )

        verification_summary = get_data(
            "/verification/summary"
        )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Verified Comparisons",
            verification_summary["total_verified"]
        )

        c2.metric(
            "Fingerprint Matches",
            verification_summary["fingerprint_matches"]
        )

        c3.metric(
            "Non-Matches",
            verification_summary["non_matches"]
        )

        c4.metric(
            "Verification Errors",
            verification_summary["verification_errors"]
        )

        verification_results = get_data(
            "/verification/results"
        )

        if not verification_results:

            st.info(
                "No recorded verification results available."
            )

        else:

            verification_df = pd.DataFrame(
                verification_results
            )

            st.subheader("Verification Outcomes")

            outcome_counts = (
                verification_df["status"].value_counts()
            )

            st.bar_chart(outcome_counts)

            c1, c2 = st.columns(2)

            with c1:

                original_filter = st.selectbox(
                    "Registered original",
                    ["All"] + sorted(
                        verification_df[
                            "original_title"
                        ].dropna().unique().tolist()
                    ),
                    key="verification_original_filter"
                )

            with c2:

                status_filter = st.selectbox(
                    "Verification outcome",
                    [
                        "All",
                        "Fingerprint match",
                        "No fingerprint match",
                        "Verification error"
                    ],
                    key="verification_status_filter"
                )

            filtered = verification_df.copy()

            if original_filter != "All":

                filtered = filtered[
                    filtered["original_title"]
                    == original_filter
                ]

            if status_filter != "All":

                filtered = filtered[
                    filtered["status"]
                    == status_filter
                ]

            display_df = filtered.copy()

            for column in [
                "score",
                "coverage",
                "candidate_coverage"
            ]:

                display_df[column] = (
                    display_df[column] * 100
                ).round(2)

            st.dataframe(
                display_df[
                    [
                        "original_title",
                        "video_url",
                        "status",
                        "score",
                        "coverage",
                        "candidate_coverage",
                        "matched_duration",
                        "method",
                        "case_id",
                        "run_id"
                    ]
                ],
                column_config={
                    "original_title": "Original Video",
                    "video_url": st.column_config.LinkColumn(
                        "Verified Video URL"
                    ),
                    "status": "Verification Status",
                    "score": st.column_config.ProgressColumn(
                        "Similarity",
                        min_value=0,
                        max_value=100,
                        format="%.2f%%"
                    ),
                    "coverage": st.column_config.ProgressColumn(
                        "Original Coverage",
                        min_value=0,
                        max_value=100,
                        format="%.2f%%"
                    ),
                    "candidate_coverage":
                        st.column_config.ProgressColumn(
                            "Candidate Coverage",
                            min_value=0,
                            max_value=100,
                            format="%.2f%%"
                        ),
                    "matched_duration":
                        st.column_config.NumberColumn(
                            "Matched Duration (s)",
                            format="%.2f"
                        ),
                    "method": "Detection Method",
                    "case_id": "Case ID",
                    "run_id": "Monitoring Run"
                },
                use_container_width=True,
                hide_index=True
            )

            st.subheader("Detailed Verification Evidence")

            for _, item in filtered.iterrows():

                video_name = item["video_url"].split("/")[-1]

                with st.expander(
                    f"{video_name} | {item['status']}"
                ):

                    c1, c2, c3 = st.columns(3)

                    c1.metric(
                        "Similarity",
                        f"{item['score'] * 100:.2f}%"
                    )

                    c2.metric(
                        "Original Coverage",
                        f"{item['coverage'] * 100:.2f}%"
                    )

                    c3.metric(
                        "Matched Duration",
                        f"{item['matched_duration']:.2f} s"
                    )

                    st.write(
                        "**Original video:**",
                        item["original_title"]
                    )

                    st.write(
                        "**Video URL:**",
                        item["video_url"]
                    )

                    st.write(
                        "**Detection method:**",
                        item["method"]
                    )

                    st.write(
                        "**Monitoring run:**",
                        item["run_id"]
                    )

                    st.write(
                        "**Verified at (UTC):**",
                        item["verified_at"]
                    )

                    st.write("**Discovery URLs:**")

                    for url in item["candidate_urls"]:

                        st.write(url)

                    st.json(item["evidence"])

            st.download_button(
                "Download Verification Report",
                data=display_df.to_csv(index=False),
                file_name="verification_results.csv",
                mime="text/csv",
                key="download_verification_report"
            )


    elif page == "Monitoring Sources":

            st.title("Monitoring Sources")

            config = get_data("/monitoring/sources")

            c1, c2 = st.columns(2)

            c1.metric(
                "Crawler Interval",
                str(config["scan_interval_minutes"])
                + " min"
            )

            c2.metric(
                "Search Interval",
                str(config.get("search_interval_minutes", 60))
                + " min"
            )

            st.subheader("Configured Sources")

            st.dataframe(
                config["sources"],
                use_container_width=True
            )

            st.subheader("Add Authorized Source")

            source_name = st.text_input(
                "Source name"
            )

            source_url = st.text_input(
                "Website URL",
                placeholder="http://127.0.0.1:9000"
            )

            authorized = st.checkbox(
                "I have permission to monitor this source"
            )

            if st.button("Add Monitoring Source"):

                if not source_name or not source_url:
                    st.warning("Enter source name and URL")

                elif not authorized:
                    st.warning("Authorization is required")

                else:
                    response = requests.post(
                        BASE + "/monitoring/sources",
                        params={
                            "name": source_name,
                            "url": source_url,
                            "authorized": authorized
                        },
                        timeout=15
                    )

                    if response.ok:
                        st.success(response.json()["status"])
                    else:
                        st.error(response.json().get("detail"))


            st.subheader("Manual Local Scan")

            if st.button("Scan Local Videos"):

                with st.spinner("Scanning candidate videos..."):

                    response = requests.post(
                        BASE + "/scan",
                        timeout=600
                    )

                    response.raise_for_status()
                    st.json(response.json())

            st.caption(
                "Automatic monitoring requires scheduler.py "
                "to be running separately."
            )


    elif page == "Monitoring Activity":

        st.title("Monitoring Activity")

        st.caption(
            "Automatic monitoring statistics "
            "and execution history"
        )

        activity = get_data("/monitoring/activity")

        config = activity["configuration"]

        settings = config.get("scheduler", {})

        if activity["scheduler_running"]:

            st.success(
                "Monitoring scheduler is active"
            )

        else:

            st.warning(
                "Monitoring scheduler is stopped"
            )

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Total Executions",
            activity["total_runs"]
        )

        c2.metric(
            "Successful Executions",
            activity["successful_runs"]
        )

        c3.metric(
            "Success Rate",
            f"{activity['success_rate']:.1f}%"
        )

        c4.metric(
            "Failed Executions",
            activity["failed_runs"]
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Running Jobs",
            activity["running_jobs"]
        )

        c2.metric(
            "Partial Executions",
            activity["partial_runs"]
        )

        c3.metric(
            "Interrupted Executions",
            activity["interrupted_runs"]
        )

        st.divider()

        st.subheader("Monitoring Configuration")

        c1, c2 = st.columns(2)

        with c1:

            st.metric(
                "Crawler Interval",
                f"{config['scan_interval_minutes']} min"
            )

            st.write(
                "Configured:",
                "Enabled"
                if settings.get("crawler_enabled", True)
                else "Disabled"
            )

        with c2:

            st.metric(
                "Search Interval",
                f"{config.get('search_interval_minutes', 60)} min"
            )

            st.write(
                "Configured:",
                "Enabled"
                if settings.get("search_enabled", True)
                else "Disabled"
            )

        st.caption(
            "Configured jobs may be disabled by "
            "scheduler command-line options."
        )

        st.subheader("Job Performance")

        jobs = activity["jobs"]

        if jobs:

            job_df = pd.DataFrame(jobs)

            job_df["average_duration"] = (
                job_df["average_duration"].round(3)
            )

            st.dataframe(
                job_df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info("No monitoring executions recorded")

        st.divider()

        st.subheader("Execution History")

        c1, c2 = st.columns(2)

        with c1:

            job_filter = st.selectbox(
                "Job type",
                [
                    "All",
                    "web_crawler",
                    "hybrid_search",
                    "candidate_verification"
                ]
            )

        with c2:

            status_filter = st.selectbox(
                "Execution status",
                [
                    "All",
                    "success",
                    "partial",
                    "failed",
                    "running",
                    "interrupted"
                ]
            )

        limit = st.slider(
            "Recent records",
            min_value=10,
            max_value=200,
            value=50,
            step=10
        )

        history = get_data(
            f"/monitoring/history?limit={limit}"
        )

        if history:

            df = pd.DataFrame(history)

            for column in [
                "started_at",
                "finished_at"
            ]:

                df[column] = pd.to_datetime(
                    df[column],
                    utc=True,
                    errors="coerce"
                ).dt.tz_convert(
                    "Asia/Kolkata"
                ).dt.strftime(
                    "%d-%m-%Y %H:%M:%S"
                )

            if job_filter != "All":

                df = df[
                    df["job_name"] == job_filter
                ]

            if status_filter != "All":

                df = df[
                    df["status"] == status_filter
                ]

            st.dataframe(
                df[
                    [
                        "id",
                        "job_name",
                        "started_at",
                        "finished_at",
                        "duration_seconds",
                        "status"
                    ]
                ],
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Execution timestamps are displayed in IST."
            )

            chart_df = df[
                df["duration_seconds"].notna()
            ].sort_values("id")

            if not chart_df.empty:

                st.subheader(
                    "Execution Duration Trend"
                )

                st.line_chart(
                    chart_df.set_index("id")[
                        "duration_seconds"
                    ]
                )

            st.subheader("Detailed Execution Logs")

            for record in df.to_dict("records"):

                with st.expander(
                    f"Run #{record['id']} — "
                    f"{record['job_name']} — "
                    f"{record['status']}"
                ):

                    st.write(
                        "Started:",
                        record["started_at"]
                    )

                    st.write(
                        "Duration:",
                        record["duration_seconds"],
                        "seconds"
                    )

                    st.json(
                        record.get("details") or {}
                    )

            st.download_button(
                "Export Execution History",
                df.to_csv(index=False),
                file_name="monitoring_history.csv",
                mime="text/csv"
            )

        else:

            st.info("No execution history available")

        if st.button("Refresh Monitoring Activity"):

            st.rerun()



    elif page == "Detection Cases":

        st.title("Detection Cases")

        cases = get_data("/cases")

        st.metric("Total Detection Cases", len(cases))

        if not cases:
            st.info("No matching videos detected")

        for case in cases:

            with st.expander(
                f"Case {case['id']} — {case['source']}"
            ):

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "Similarity",
                    f"{case['score'] * 100:.1f}%"
                )

                c2.metric(
                    "Coverage",
                    f"{case['coverage'] * 100:.1f}%"
                )

                c3.metric(
                    "Status",
                    case["status"]
                )

                st.progress(
                    max(0.0, min(1.0, case["score"]))
                )

                st.subheader("Detection Evidence")

                try:
                    st.json(json.loads(case["evidence"]))
                except (ValueError, TypeError):
                    st.write(case["evidence"])

                decision = st.selectbox(
                    "Review Decision",
                    [
                        "authorized",
                        "dismissed",
                        "approved for draft"
                    ],
                    key=f"status_{case['id']}"
                )

                if st.button(
                    "Save Review",
                    key=f"save_{case['id']}"
                ):

                    response = requests.post(
                        BASE + f"/cases/{case['id']}/review",
                        params={"status": decision},
                        timeout=15
                    )

                    response.raise_for_status()
                    st.rerun()

                if case["status"] == "approved for draft":

                    draft = (
                        "DRAFT — NOT SUBMITTED\n\n"
                        f"Case ID: {case['id']}\n"
                        f"Candidate: {case['source']}\n"
                        f"Evidence: {case['evidence']}\n\n"
                        "Rights holder: [Complete]\n"
                        "Authorization: [Verify]\n"
                        "Copyright exceptions: [Review]\n"
                        "Requested action: Review and "
                        "remove if infringing."
                    )

                    st.download_button(
                        "Download Review Draft",
                        draft,
                        file_name=f"case_{case['id']}.txt",
                        key=f"draft_{case['id']}"
                    )


    elif page == "Notifications":

        st.header("Notifications")

        st.caption(
            "Automatic alerts generated when new "
            "video fingerprint matches are detected."
        )

        summary = get_data("/alerts/summary")

        c1, c2, c3 = st.columns(3)

        c1.metric("Total Alerts", summary["total"])
        c2.metric("Unread Alerts", summary["unread"])
        c3.metric("Read Alerts", summary["read"])

        st.divider()

        left, right = st.columns(2)

        with left:

            filter_option = st.selectbox(
                "Filter notifications",
                ["All", "Unread", "Read"]
            )

        with right:

            if st.button(
                "Mark all as read",
                disabled=summary["unread"] == 0
            ):

                response = requests.post(
                    f"{BASE}/alerts/read-all",
                    timeout=15
                )

                response.raise_for_status()

                st.rerun()

        alerts = get_data("/alerts?limit=500")

        if filter_option == "Unread":

            alerts = [
                a for a in alerts
                if not a["is_read"]
            ]

        elif filter_option == "Read":

            alerts = [
                a for a in alerts
                if a["is_read"]
            ]

        if not alerts:

            st.info("No notifications found.")

        for alert in alerts:

            with st.container(border=True):

                left, right = st.columns([4, 1])

                with left:

                    st.subheader(
                        alert["original_title"]
                    )

                    st.write(alert["message"])

                with right:

                    if alert["is_read"]:

                        st.caption("Read")

                    else:

                        st.warning("Unread")

                c1, c2, c3 = st.columns(3)

                c1.metric(
                    "Similarity",
                    f"{alert['score'] * 100:.2f}%"
                )

                c2.metric(
                    "Original Coverage",
                    f"{alert['coverage'] * 100:.2f}%"
                )

                c3.metric(
                    "Matched Duration",
                    f"{alert['matched_duration']:.2f} s"
                )

                st.write(
                    "**Detection method:**",
                    alert["method"]
                )

                st.write(
                    "**Source:**",
                    alert["source"]
                )

                st.write(
                    "**Case ID:**",
                    alert["case_id"]
                )

                st.write(
                    "**Case status:**",
                    alert["case_status"]
                )

                created = pd.to_datetime(
                    alert["created"],
                    unit="s",
                    utc=True
                ).tz_convert("Asia/Kolkata")

                st.caption(
                    "Detected: "
                    + created.strftime(
                        "%d %b %Y, %I:%M:%S %p"
                    )
                )

                if alert.get("source_url"):

                    st.write(
                        "**Source URL:**",
                        alert["source_url"]
                    )

                with st.expander("Detection Evidence"):

                    try:

                        evidence = json.loads(
                            alert["evidence"]
                        )

                        st.json(evidence)

                    except (ValueError, TypeError):

                        st.write(alert["evidence"])

                if not alert["is_read"]:

                    if st.button(
                        "Mark as read",
                        key=f"read_alert_{alert['id']}"
                    ):

                        response = requests.post(
                            f"{BASE}/alerts/"
                            f"{alert['id']}/read",
                            timeout=15
                        )

                        response.raise_for_status()

                        st.rerun()

except requests.RequestException as e:

    st.error(f"Backend connection error: {e}")

    st.info(
        "Ensure FastAPI is running on port 8000."
    )
