# Threat model, layer 1: the hosted service

Question: inside the container, which part does a request reach, and where does data from outside end up?

This page is the closer diagram of TB2 in `threat-model.md`, which holds the scope tables, the threats and the countermeasures. It ranks at level 8, like that page.

```mermaid
flowchart TB
    accTitle: Threat model, layer 1: the hosted service
    accDescr: Inside the container, one uvicorn process running as uid 10001. Requests from the internet come through Railway's edge proxy to the routes of api.py. The check routes, analyze, generate and the models page, wait for one of 2 slots under an 80 second deadline in analysis.py, then fetch.py runs git against the analysed repository in one kept clone per repository on the container's disk, lost on every redeploy, refreshed with one fetch rather than cloned again, held by one lock per repository and bounded by a count, a byte budget and a free-disk floor. The bytes go to the drifter core: read_sources, the parsers, the glob, the comparison and the ownership check, which run in the same process with no isolation. The models page reaches the generators through Frontend.model_drift, not through read_sources. analyze saves one run file to the result store and the analysis route reads it back. The course routes keep one session in memory. The tester routes keep up to 50 sessions in memory and call any public system URL through client.py, which refuses non-public addresses on Railway. One tester route starts a pytest subprocess and returns its results. client.py and uvicorn write log lines to stdout. In the browser, the console frames the models page and the two exchange postMessage.

    Net(["Internet callers<br/>TL1, TL2"])
    Edge["Railway's edge proxy"]
    Repo[("Analysed repository<br/>on GitHub, TL3")]
    Target["Any public system URL"]
    Net -- HTTP --> Edge

    subgraph TB2["TB2: the container, one uvicorn process, uid 10001"]
        Api["api.py routes<br/>/system, /, /models/view"]
        Analysis["analysis.py<br/>2 slots, 80 s deadline"]
        Fetch["fetch.py<br/>git in one kept clone per repository"]
        Core["drifter core, same process, no isolation<br/>read_sources, parsers, glob,<br/>comparison, ownership"]
        Store[("Result store<br/>one file per run")]
        Clones[("Kept clones, container disk<br/>at most 10 and 2 GiB, lost on redeploy")]
        Course["course.py routes"]
        CSess[("Course session<br/>one, in memory")]
        Tester["Tester routes<br/>/tester"]
        TSess[("Tester sessions<br/>up to 50, in memory")]
        Client["client.py<br/>refuses non-public addresses"]
        Pytest["pytest subprocess<br/>one at a time, 120 s"]
        Logs[("Log lines<br/>stdout")]
    end

    Page(["Browser: the console<br/>frames the models page"])

    Edge --> Api
    Edge --> Course
    Edge --> Tester
    Api -- analyze, generate, /models/view --> Analysis --> Fetch
    Fetch -- clone, fetch blobs --> Repo
    Fetch -- one per repository --> Clones
    Fetch -- bytes --> Core
    Core -- answer --> Analysis
    Analysis -- saves once --> Store
    Store -- GET /system/analysis/id --> Api
    Course --> CSess
    Tester --> TSess
    Tester -- setup, 33 tests --> Client --> Target
    Tester -- POST /tester/unit/group --> Pytest
    Client -- one line per call --> Logs
    Api -- pages --> Page
    Page -- postMessage, both ways --> Page
```

A rounded box is a party outside the container, a cylinder is a store.

## Checked against the models

| Part or flow here | In the models | Verdict |
|---|---|---|
| api.py routes | `dependency.md` layer 1: `GitHub_Connector.api` | matches |
| analysis.py, the 2 slots and the deadline | `data-flow.md` premises: "`analyze` takes its deadline at arrival ... waits for a slot" | matches; the 80 s figure is from `Source/GitHub_Connector/settings.py:40`, the model states no number |
| fetch.py and the kept clone cache | `data-flow.md`: "Git reader: one kept clone per repository ... refreshed with one fetch, kept for the next request", and its premise on what is kept, where, and that a failed refresh is still a 404 | matches; the cache is on the container's own disk, never the run store's volume, and `Source/GitHub_Connector/fetch.py` states the three bounds (`CACHED_REPOS`, `MAX_CACHE_BYTES`, `MIN_FREE_BYTES`), which the model does not number |
| drifter core and its steps | `data-flow.md`: the `drifter.check` box, `read_sources` to `answer` | matches |
| Result store, saved once, served again | `data-flow.md`: "saved once", "GET /system/analysis/id serves them again" | matches |
| `/models/view` takes a slot and clones | `data-flow.md`, the paragraph under "What sees a change" | matches, coarser: the diagram draws one edge into the core for the three routes, and the model says the page "reads through `Frontend.model_drift`, not through `read_sources`" |
| course.py and its session | `dependency.md` layer 2: `GitHub_Connector.course`, "sessions" | matches the module map; no model draws the flow |
| Tester routes, client.py, tester sessions | `dependency.md` layer 1: `Tester`, "its routes, its HTTP client and its tests" | matches the module map; no model draws the flow |
| pytest subprocess | not drawn | gap in the models |
| Log lines | not drawn | gap in the models |
| The console framing the models page, postMessage | `data-flow.md`: "the console, which frames the page" | matches; the model does not draw the messages |
