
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


st.sidebar.title("🛡️ ARGUS-ID")
st.sidebar.caption("Intelligent Video Monitoring")

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Register Video",
        "Search Discovery",
        "Monitoring Sources",
        "Detection Cases"
    ]
)

if st.sidebar.button("Refresh Dashboard"):
    st.rerun()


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
                        "creator": creator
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
                        "fp_version"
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
            "Metadata-based discovery of potential video matches"
        )

        results = get_data("/search/results")

        st.info(
            "Search relevance is not visual similarity "
            "or proof of copyright infringement."
        )

        if results:

            df = pd.DataFrame(results)

            defaults = {
                "source_type": "unknown",
                "relevance_score": 0,
                "status": "review pending",
                "discovered_at": "",
                "last_seen": "",
                "description": ""
            }

            for column, default in defaults.items():

                if column not in df.columns:
                    df[column] = default
                else:
                    df[column] = df[column].fillna(default)

            df["relevance_score"] = pd.to_numeric(
                df["relevance_score"],
                errors="coerce"
            ).fillna(0)

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Total Discoveries",
                len(df)
            )

            c2.metric(
                "High Relevance",
                int((df["relevance_score"] >= 70).sum())
            )

            c3.metric(
                "Video Platforms",
                int((df["source_type"] == "video platform").sum())
            )

            c4.metric(
                "Pending Reviews",
                int((df["status"] == "review pending").sum())
            )

            st.subheader("Filter Discoveries")

            c1, c2 = st.columns(2)

            with c1:

                selected = st.selectbox(
                    "Registered video",
                    ["All"] + sorted(
                        df["original_title"].dropna().unique().tolist()
                    )
                )

            with c2:

                source = st.selectbox(
                    "Source type",
                    ["All"] + sorted(
                        df["source_type"].unique().tolist()
                    )
                )

            minimum_score = st.slider(
                "Minimum relevance score",
                min_value=0,
                max_value=100,
                value=0
            )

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

            df = df[
                df["relevance_score"] >= minimum_score
            ]

            if keyword:

                df = df[
                    df["title"].fillna("").str.contains(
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

            df = df.sort_values(
                "relevance_score",
                ascending=False
            )

            st.caption(
                f"Showing {len(df)} matching discoveries"
            )

            st.dataframe(
                df[
                    [
                        "original_title",
                        "title",
                        "url",
                        "source_type",
                        "relevance_score",
                        "status",
                        "last_seen"
                    ]
                ],
                column_config={
                    "url": st.column_config.LinkColumn(
                        "Source URL"
                    ),
                    "relevance_score":
                        st.column_config.ProgressColumn(
                            "Relevance",
                            min_value=0,
                            max_value=100,
                            format="%.1f"
                        )
                },
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Export Filtered Search Results",
                df.to_csv(index=False),
                file_name="search_results.csv",
                mime="text/csv"
            )

        else:

            st.info("No search results available")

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


except requests.RequestException as e:

    st.error(f"Backend connection error: {e}")

    st.info(
        "Ensure FastAPI is running on port 8000."
    )
