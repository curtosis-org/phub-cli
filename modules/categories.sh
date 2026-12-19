#!/usr/bin/env bash

get_categories() {
    local response

    if ! response=$(curl -fsSL --retry 1 --max-time 15 "https://www.pornhub.com/webmasters/categories"); then
        printf '%s\n' 'Failed to fetch categories from the API.' >&2
        return 1
    fi

    if ! jq -er '
        .categories
        | if type != "array" then error("expected categories array") else . end
        | map(objects | select((.id | tostring | test("^[0-9]+$")) and (.category | type == "string")))
        | map(.category |= (
            gsub("[[:cntrl:]]|-"; " ") | split(" ")
            | map(if test("^(ai|hd|vr|pov|sfw)$"; "i") then ascii_upcase
                  else (.[:1] | ascii_upcase) + .[1:] end)
            | join(" ")
        ))
        | sort_by(.category)
        | map("\(.id)|\(.category)")
        | join("\n")
    ' <<< "$response" 2>/dev/null; then
        printf '%s\n' 'Unexpected categories API response.' >&2
        return 1
    fi
}
