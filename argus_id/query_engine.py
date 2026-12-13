
import re


STOPWORDS = {
    "a", "an", "the", "is", "of",
    "in", "on", "and", "to", "with",
    "for", "this", "that", "it",
    "featuring", "using", "has"
}


def clean_text(value):

    return re.sub(
        r"\s+",
        " ",
        (value or "").strip()
    )


def unique_queries(queries):

    results = []

    seen = set()

    for query in queries:

        query = clean_text(query)

        key = query.casefold()

        if query and key not in seen:

            seen.add(key)

            results.append(query)

    return results


def extract_creator(creator):

    creator = clean_text(creator)

    name = re.sub(
        r"\([^)]*\)",
        "",
        creator
    ).strip()

    return name or creator


def extract_keywords(keywords):

    return [
        clean_text(item)
        for item in (keywords or "").split(",")
        if clean_text(item)
    ]


def description_terms(description):

    words = re.findall(
        r"[\w-]+",
        (description or "").lower()
    )

    words = [
        word for word in words
        if word not in STOPWORDS
    ]

    return " ".join(
        list(dict.fromkeys(words))[:12]
    )


def remove_creator(title, creator):

    if not creator:
        return title

    return clean_text(
        re.sub(
            re.escape(creator),
            "",
            title,
            flags=re.IGNORECASE
        )
    )


def generate_search_plan(original):

    title = clean_text(
        original.get("title")
    )

    creator = extract_creator(
        original.get("creator")
    )

    keywords = extract_keywords(
        original.get("keywords")
    )

    visual_terms = description_terms(
        original.get("description")
    )

    if not title:

        raise ValueError(
            "Original title is required"
        )

    exact_title = title.replace('"', '')

    keyword_query = " ".join(
        keywords[:4]
    )

    creator_query = clean_text(
        f"{title} {creator}"
    )

    independent_title = remove_creator(
        title,
        creator
    )

    web_queries = [

        f'"{exact_title}"',

        f'{title} repost OR reupload',

        f'{title} filetype:mp4',

        f'{title} -site:youtube.com',

        f'{keyword_query} video'
        if keyword_query else "",

        creator_query
    ]

    video_queries = [

        creator_query,

        keyword_query,

        visual_terms,

        independent_title,

        f'{title} clip',

        f'{title} reupload'
    ]

    return {

        "web": unique_queries(
            web_queries
        ),

        "video": unique_queries(
            video_queries
        )
    }
