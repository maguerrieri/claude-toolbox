# The jq helpers the listing uses: a date in local time, an entry's heading
# line, its Why line and its indented text, control characters shown as ? (a
# hand-edited file may hold one), and newest-first order.
def clean: gsub("[\u0001-\u0008\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2064\u2066-\u2069\ufeff\u00ad\u061c\u180e\ufff9-\ufffb\udb40\udc00-\udb40\udc7f]"; "?");
def when: (.at | (fromdateiso8601? // null)) as $t
	| if $t == null then "?" else ($t | strflocaltime("%Y-%m-%d %H:%M")) end;
def num: (.id[1:] | tonumber? // 0);
def heading: ([.id, when] + (if (.ref | type) == "string" then [.ref] else [] end))
	| map(clean) | join(" · ");
def why: if (.why | type) == "string" then ["    Why: " + (.why | split("\n") | join(" ") | clean)] else [] end;
def body: (.text | split("\n") | map("    " + clean) | join("\n"));
def show: "  " + heading + "\n" + (why + [body] | join("\n"));
def section($title): if length == 0 then empty
	else ($title + " (\(length)):"), (.[] | show) end;

sort_by(.at, num) | reverse
| if length == 0 then "This session's ledger has no entries." else
	([.[] | select(.kind == "need" and .resolved_at == null)] | section("Open needs")),
	([.[] | select(.kind == "decision")] | section("Decisions")),
	([.[] | select(.kind == "need" and .resolved_at != null)] | section("Resolved needs"))
  end
