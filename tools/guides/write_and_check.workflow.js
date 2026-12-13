export const meta = {
  name: 'local-guides-verify',
  description: 'Re-verify today and write four local guides (restaurants, hikes, things to do, breweries) from saved research, then fact-check each guide',
  phases: [
    { title: 'Write', detail: 'one agent per guide re-verifies every place today and writes page-ready entries' },
    { title: 'Check', detail: 'one skeptic per guide re-opens the sources and tests every statement' },
  ],
}

// The workflow that wrote and fact-checked the four local guides on 2026-12-12 and 13: one writer per guide
// re-verifies every place on the day and writes page-ready entries, then one fact-checker per guide re-opens
// the sources and tests every statement. Kept as the starting point for the next guides.
//
// To reuse it: set WORK to a working folder that holds the candidate lists the GUIDES entries name (a list of
// places to consider per guide, as JSON), edit GUIDES, and run it with the Workflow tool, passing {today: "YYYY-MM-DD"}.
// Then: python3 tools/guides/assemble.py <journal.jsonl of the run> <out_dir> --digest
//       add the guide to tools/guides/meta.json and tools/guides/index.json
//       python3 tools/guides/make_guides.py <out_dir> . tools/guides/meta.json <UTC time, e.g. 2026-12-13T02:53:00+00:00>
//       python3 tools/build_site.py && python3 tools/check_site.py
// (The meta block has to be the first thing in a workflow script, so these notes sit under it.)
const WORK = (args && args.work) || '/path/to/a/working/folder'   // candidate lists and scratch files live here
const S = WORK
const TODAY = (args && args.today) || '2026-12-12'

const GUIDES = [
  {
    key: 'restaurants',
    title: 'Restaurants near the house (Swannanoa, Black Mountain, east and central Asheville)',
    inputs: [S + '/restaurants-scout.json'],
    extra: `Earlier partial work (cached pages, may help you find URLs, do not trust it as current): ${S}/rest-verify/ .
For each restaurant give, where the restaurant itself states it: the kind of food, whether it takes reservations and how a party of 10 to 19 should book or whether it does not seat parties that large, the days it is closed, whether dogs are allowed on a patio, and anything for children (a kids menu).
A separate guide already covers breweries and bars and lists: Daymakers Slider Bar, Pisgah Brewing Company, Old Town District, Lookout Brewing Company, Black Mountain Brewing, Creekside Taphouse, Highland Brewing Company, French Broad River Brewery, Wicked Weed Brewing Brew Pub, Urban Orchard Cider Company. Do not repeat those here.
Fact labels to use (only the ones you can fill): Food, Large groups, Reservations, Closed, Dogs, Children, Parking, Good to know.`,
  },
  {
    key: 'hikes',
    title: 'Hikes and walks near the house (Swannanoa, Black Mountain, Montreat, the Blue Ridge Parkway near Asheville)',
    inputs: [S + '/trails-scout.json'],
    extra: `Trail status matters most here. For every trail open the land manager's own page today (National Park Service Blue Ridge Parkway road and trail status pages, US Forest Service Pisgah National Forest alerts and recreation pages, NC State Parks, the Town of Black Mountain, Montreat, Warren Wilson College, a land trust) and state what is open now. Several trails and Parkway sections were closed after Hurricane Helene and high Parkway sections close in winter weather: say so plainly when it applies, and name the page a visitor should check on the day.
For each walk give: distance (say whether it is a loop, out and back, or one way), difficulty in plain words as the land manager describes it, the trailhead and where to park, the rule for dogs, and whether there are restrooms, each only if a source states it.
Keep a spread: include easy walks that suit a mixed group with children and grandparents (a lake loop, a greenway, a short waterfall or overlook walk) as well as two or three longer hikes. Lake Tomahawk Park's loop belongs in this guide.
Fact labels to use (only the ones you can fill): Distance, Difficulty, Trailhead, Parking, Dogs, Restrooms, Season, Good to know.`,
  },
  {
    key: 'things-to-do',
    title: 'Things to do near the house (Black Mountain, the Swannanoa Valley and Asheville)',
    inputs: [S + '/black-mountain-scout.json', S + '/asheville-scout.json'],
    extra: `Pick the places and activities a first-time group would most want, from both files, with variety: for example a big-ticket attraction, a scenic drive or overlook stop, a museum or craft stop, a walkable downtown, something for a rainy day, something for children, something outdoors that is not a plain hike. Do not include plain hiking trails or Lake Tomahawk Park (a separate hikes guide has them), and do not include restaurants, breweries or bars (separate guides have them).
For seasonal things (tubing, outdoor pools, some tours) say which season they run. A place closed for the winter can be listed only if its own site states when it reopens, and the entry must say it is closed now.
Check the "checked_but_not_included" lists for things that may have opened since 2026-11-28 (for example Beacon Park in Swannanoa): include one only if a source dated in the last few weeks shows it is open to the public now.
For each give, where the operator states it: whether tickets or timed entry are needed (no amounts), how long a visit takes, whether groups can book, the rule for dogs, what there is for children, and the season or days closed.
Fact labels to use (only the ones you can fill): Tickets, Time needed, Large groups, Dogs, Children, Season, Closed, Parking, Good to know.`,
  },
  {
    key: 'breweries',
    title: 'Breweries and bars near the house (Swannanoa, Black Mountain and Asheville)',
    inputs: [S + '/breweries-bars.json'],
    extra: `This file was already verified once on 2026-11-28 (top10 plus alternates, with flags and open questions). Your job is lighter than a fresh survey: re-open each official site today, confirm each place is still open and that nothing in the flags has changed (for example Highland Brewing's rule for dogs indoors and whether its pizza restaurant is open, Black Mountain Brewing's upper deck, Creekside Taphouse's opening days), then write the page-ready entries. Keep the same ten in the same order unless one fails today; use the alternates as spares 11 and 12.
For each give, where the place itself states it: what food there is, the rule for dogs, the rule for children, whether a large group can reserve space, and the days it is closed.
Fact labels to use (only the ones you can fill): Food, Large groups, Reservations, Dogs, Children, Closed, Parking, Good to know.`,
  },
]

const RULES = `
HARD RULES
1. Never invent or guess. A statement may appear only if a source you opened TODAY supports it. If you cannot confirm something, leave it out of the page fields and list it under "unknowns".
2. Every listed place must be shown to be open to the public now. Look for something dated in about the last 60 days: an events calendar with December 2026 dates, a dated notice, a dated news item, an official status page. An undated page alone is weak evidence, so look for a second sign. If you cannot show a place is open now, do not list it: put it in "left_out" with the reason.
3. Hurricane Helene (late September 2024) hit this valley hard. For each place check whether anything a visitor should still know applies (it moved, it was rebuilt, it is partly open, a section is closed). Put one plain sentence in "helene", or an empty string when nothing applies or nothing was found.
4. Privacy. Never put the rental house's street address, its owners' names or any personal detail into a search query, a URL or any request to an outside service. For lookups say "Swannanoa, NC". Drive figures are measured from a public point, the junction of US 70 and Whitson Avenue in the centre of Swannanoa (latitude 35.60193, longitude -82.39779), never from the house.
5. Sources. Prefer the place's own website, then official bodies (a town, the National Park Service, the US Forest Service, NC State Parks, the county tourism board), then dated local news. Fetch pages directly (for example: curl -sL --max-time 40 -A "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36" URL, or your fetch tool). Use web search sparingly, only to fill a gap, because the search allowance is limited. Yelp, Tripadvisor, Facebook and Instagram usually cannot be read: do not rely on them and do not cite what you could not open.
6. Do not create, change or delete any file under /home/user/DADSwebsite. Put scratch files only under your own work folder (given below).
7. Road figures. Reuse the miles and minutes in the input file when the address has not changed. For a new place, geocode the PLACE's own public address (OpenStreetMap Nominatim) and ask the public router: https://router.project-osrm.org/route/v1/driving/-82.39779,35.60193;LON,LAT?overview=false (distance in metres, duration in seconds). Round to 0.1 mile and whole minutes.

HOW TO WRITE THE TEXT FIELDS (they are printed on the page exactly as you write them)
- Plain, short, factual sentences in US English, in your own words. Never copy a sentence from a source.
- No em dashes, no semicolons, no exclamation marks, no brackets or placeholders.
- No praise words (best, amazing, must-visit, hidden gem, iconic, famous, favorite, beloved) and no "we", "our" or "you will love".
- When a statement is a policy or a claim by the place, say who says it: "The brewery says leashed dogs are welcome on the patio."
- No dollar amounts and no clock-time opening hours (both change too often). Do say which days a place is closed and which season it runs, when its own site states that, and whether something is free or needs a ticket.
- No dates of one-off events. Recurring things are fine ("trivia on Tuesdays").
- "summary": one or two sentences saying what the place is.
- "good_for": two to five short phrases a guest can scan, each starting with a capital letter and each backed by something in summary or facts (for example "Large groups", "Dogs on the patio", "Rainy days", "Children").
- "facts": two to six rows of {label, value}. Use only the labels listed for your guide. Each value is one or two sentences.
- "kind": two to six words, no capital letter unless a proper noun (for example "brewery taproom and music venue").
- "area": the town or neighbourhood only (for example "Swannanoa", "Black Mountain", "East Asheville", "Downtown Asheville", "Montreat").

CHOOSING AND ORDERING
- Up to 12 places with full detail: the first 10 are the list, numbers 11 and 12 are spares in case a fact-checker removes one. Fewer is fine if fewer can be verified.
- Only places verified open now. Prefer places closer to Swannanoa, keep variety, and prefer places that suit a large group, dogs or children when the place itself says so.
- Order by road miles from the centre of Swannanoa, nearest first. This is an order by distance, not a ranking by quality.
`

const PLACE = {
  type: 'object',
  properties: {
    name: { type: 'string' },
    kind: { type: 'string' },
    area: { type: 'string' },
    summary: { type: 'string' },
    good_for: { type: 'array', items: { type: 'string' } },
    facts: { type: 'array', items: { type: 'object', properties: { label: { type: 'string' }, value: { type: 'string' } }, required: ['label', 'value'] } },
    address: { type: 'string', description: 'street address or trailhead as the official source gives it' },
    phone: { type: 'string', description: 'empty string if none found' },
    url: { type: 'string', description: 'the official page a guest should open' },
    miles_from_swannanoa_center: { type: 'number' },
    minutes_from_swannanoa_center: { type: 'number' },
    open_evidence: { type: 'string', description: 'what shows it is open now, with the date of that evidence' },
    open_evidence_url: { type: 'string' },
    helene: { type: 'string', description: 'one sentence, or empty string' },
    sources: { type: 'array', items: { type: 'string' }, description: 'every URL opened today that supports this entry' },
    confidence: { type: 'string', enum: ['high', 'moderate'] },
    unknowns: { type: 'array', items: { type: 'string' }, description: 'things looked for and not confirmed; not shown on the page' },
  },
  required: ['name', 'kind', 'area', 'summary', 'good_for', 'facts', 'address', 'phone', 'url', 'miles_from_swannanoa_center', 'minutes_from_swannanoa_center', 'open_evidence', 'open_evidence_url', 'helene', 'sources', 'confidence', 'unknowns'],
}

const GUIDE_SCHEMA = {
  type: 'object',
  properties: {
    guide: { type: 'string' },
    checked_on: { type: 'string', description: 'YYYY-MM-DD' },
    places: { type: 'array', items: PLACE },
    also_consider: { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, kind: { type: 'string' }, area: { type: 'string' }, url: { type: 'string' }, why: { type: 'string' } }, required: ['name', 'kind', 'area', 'url', 'why'] } },
    left_out: { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, reason: { type: 'string' } }, required: ['name', 'reason'] } },
    owner_should_confirm: { type: 'array', items: { type: 'string' } },
    notes: { type: 'array', items: { type: 'string' }, description: 'limits of this check, sites that could not be opened, anything the editor must know' },
  },
  required: ['guide', 'checked_on', 'places', 'also_consider', 'left_out', 'owner_should_confirm', 'notes'],
}

const CHECK_SCHEMA = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          name: { type: 'string' },
          verdict: { type: 'string', enum: ['ok', 'fix', 'drop', 'unverified'] },
          open_now: { type: 'string', description: 'what you saw today that shows it is open (with date), or why you could not tell' },
          problems: { type: 'array', items: { type: 'string' }, description: 'each wrong, unsupported, outdated or badly worded statement, quoting it' },
          corrected: {
            type: 'object',
            description: 'only the fields that must change, each written in full, page-ready, following the writing rules',
            properties: {
              name: { type: 'string' }, kind: { type: 'string' }, area: { type: 'string' }, summary: { type: 'string' },
              good_for: { type: 'array', items: { type: 'string' } },
              facts: { type: 'array', items: { type: 'object', properties: { label: { type: 'string' }, value: { type: 'string' } }, required: ['label', 'value'] } },
              address: { type: 'string' }, phone: { type: 'string' }, url: { type: 'string' }, helene: { type: 'string' },
            },
          },
          sources: { type: 'array', items: { type: 'string' } },
        },
        required: ['name', 'verdict', 'open_now', 'problems', 'sources'],
      },
    },
    missed: { type: 'array', items: { type: 'string' }, description: 'anything a visitor must know that the guide does not say, with the source' },
    notes: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdicts', 'missed', 'notes'],
}

function writePrompt(g) {
  return `You are preparing one page of a local guide for the website of a vacation rental house in Swannanoa, North Carolina, between Asheville and Black Mountain. The house sleeps 19 and welcomes pets. Its guests are mostly large groups: several families together, friends' weekends, team weekends. The page will be read by guests and by AI assistants that answer trip-planning questions, so every statement on it must be true today and checkable. Today is ${TODAY}.

YOUR GUIDE: ${g.title}

YOUR JOB: produce page-ready data for up to 12 places, each one re-verified today.

INPUT (research done on 2026-11-28, two weeks old; JSON on this machine): ${g.inputs.join(' and ')}. Read it first. It gives candidates, official URLs, addresses, road figures from the centre of Swannanoa, and flags. Treat it as leads, not as truth: re-open the sources today.

SPECIFIC TO THIS GUIDE
${g.extra}

YOUR WORK FOLDER (scratch files only): ${S}/work-${g.key}/
${RULES}
OUTPUT: fill the structured output. "guide" is "${g.key}", "checked_on" is ${TODAY}. In "owner_should_confirm" list the things only a phone call or a visit could settle (one line per place, with the phone number). In "notes" say plainly what you could not open or confirm. Before you finish, re-read every text field against the writing rules and fix any that break them.`
}

function checkPrompt(g, guide) {
  return `You are a skeptical fact-checker for one page of a local guide on the website of a vacation rental house in Swannanoa, North Carolina. Another researcher wrote the entries below today (${TODAY}). The page will be read by guests and quoted by AI assistants, so a wrong statement does real harm. Assume each statement is wrong until a source you open yourself, now, shows otherwise. Do not take the writer's word or the writer's sources on trust: open them.

GUIDE: ${g.title}

FOR EACH PLACE
1. Open the official URL (and a second source if the first is thin or undated). Is the place open to the public now? Look for something dated in about the last 60 days. If you cannot tell, the verdict is "unverified", not "ok".
2. Check the address and the phone number against the place's own site.
3. Check every sentence in "summary", every phrase in "good_for" and every row in "facts" against what the sources say today. Policies for dogs, children, reservations and large groups are the ones most often wrong or out of date: check them hardest. A statement the sources do not support is a problem even if it is plausible.
4. Check "helene": is anything a visitor should know missing, or stated that is no longer true?
5. Check the writing rules: plain factual sentences in the writer's own words, no em dashes, no semicolons, no exclamation marks, no praise words (best, amazing, must-visit, hidden gem, iconic, famous, favorite, beloved), no "we" or "our", no dollar amounts, no clock-time opening hours, no dates of one-off events, policies attributed to who states them.
6. Check the road figures only for plausibility (a place 5 miles away is not 3 minutes away).

VERDICTS
- "ok": open now, and every statement holds.
- "fix": open now, but something must change. Put each changed field in "corrected", written in full and page-ready under the same writing rules (for "facts" and "good_for" give the whole corrected list, not just the changed row).
- "drop": closed, moved away, or the entry is wrong at its core. Say why.
- "unverified": you could not open enough to judge. Say what you tried.
In "missed" list anything a visitor must know that the guide does not say (a closure, a seasonal gate, a booking requirement), with the source. In "notes" say what you could not open.

RULES FOR YOU
- Privacy: never put the rental house's street address, its owners' names or any personal detail in a search query, URL or request. Use "Swannanoa, NC".
- Fetch pages directly (curl -sL --max-time 40 -A "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36" URL, or your fetch tool). Use web search sparingly. Do not rely on Yelp, Tripadvisor, Facebook or Instagram.
- Do not create, change or delete any file under /home/user/DADSwebsite. Scratch files only under ${S}/check-${g.key}/ .
- Return one verdict for every place in the list, in the same order, using the same name.

THE ENTRIES TO CHECK (JSON):
${JSON.stringify({ guide: guide.guide, checked_on: guide.checked_on, places: guide.places }, null, 1)}`
}

const results = await pipeline(
  GUIDES,
  g => agent(writePrompt(g), { label: `write:${g.key}`, phase: 'Write', schema: GUIDE_SCHEMA }),
  (guide, g) => {
    if (!guide || !guide.places || !guide.places.length) {
      log(`${g.key}: the writer returned no places, nothing to check`)
      return { key: g.key, guide, check: null }
    }
    log(`${g.key}: ${guide.places.length} places written, ${guide.left_out.length} left out; fact-check starting`)
    return agent(checkPrompt(g, guide), { label: `check:${g.key}`, phase: 'Check', schema: CHECK_SCHEMA })
      .then(check => ({ key: g.key, guide, check }), e => ({ key: g.key, guide, check: null, error: String(e && e.message || e) }))
  }
)
const out = {}
GUIDES.forEach((g, i) => { out[g.key] = results[i] || null })
for (const g of GUIDES) {
  const r = out[g.key]
  if (!r) { log(`${g.key}: no result`); continue }
  const v = r.check ? r.check.verdicts : []
  log(`${g.key}: ${r.guide ? r.guide.places.length : 0} places; verdicts ok ${v.filter(x => x.verdict === 'ok').length}, fix ${v.filter(x => x.verdict === 'fix').length}, drop ${v.filter(x => x.verdict === 'drop').length}, unverified ${v.filter(x => x.verdict === 'unverified').length}`)
}
return out
