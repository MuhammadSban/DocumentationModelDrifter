# Threat model, layer 1: the CLI and the Action

Question: on an adopter's runner or a developer's machine, what does a PR author's push reach, and what does the tool write?

This page is the closer diagram of TB5 in `threat-model.md`, which holds the scope tables, the threats and the countermeasures. It ranks at level 8, like that page. The GitHub Action, `drifter.yml`, runs `drifter check` and `drifter report` on the runner with a read-only token, after its base step, `drifter.action`, picks the commits to compare.

```mermaid
flowchart TB
    accTitle: Threat model, layer 1: the CLI and the Action
    accDescr: A PR author pushes commits to the adopter's repository. On the runner or a developer's machine, drifter check reads the checkout through the local git reader: the code, the four files in /models and the commits between base and head. The same core as the hosted service judges them and the CLI prints the answer as JSON with exit code 0, 1 or 2. drifter init and drifter update write files into /models, and init also writes a CODEOWNERS line; both refuse, with exit 1 and nothing written, when a path they would write is a symbolic link or a Windows junction. drifter report reads a saved answer file and writes workflow commands to stdout and a job summary to the file GitHub names. The Action drifter.yml checks out drifter at its own commit and installs it with no dependencies, takes only the hash-locked dependencies from PyPI, picks the base and head with its base step drifter.action, runs check and report with the job's GITHUB_TOKEN held to contents: read, and uploads the answer file alone to the workflow artifact store.

    Author(["PR author<br/>TL4"])
    Dev(["Developer<br/>TL7"])

    subgraph TB5["TB5: the adopter's runner or developer machine"]
        Checkout[("The checkout<br/>code, /models, commits base..head")]
        Check["drifter check<br/>local git reader, then the core"]
        Write["drifter init, drifter update<br/>refuse a link: exit 1, nothing written"]
        Answer[("answer.json")]
        Report["drifter report"]
        Out(["stdout: the answer, exit 0, 1 or 2"])
        Gh(["Annotations and the job summary"])
        Action["drifter.yml<br/>GITHUB_TOKEN, contents: read<br/>no secrets"]
        Base["Base step, drifter.action<br/>picks base and head"]
    end

    PyPI["PyPI<br/>the locked dependencies only,<br/>each checked by hash"]
    Src["drifter at the workflow's own commit<br/>checked out from GitHub"]
    Artifacts[("Workflow artifact store<br/>the answer file alone")]

    Author -- pushes commits --> Checkout
    Dev -- runs --> Check
    Dev -- runs --> Write
    Checkout -- code, /models, commits --> Check
    Check --> Out
    Out -- saved to a file --> Answer --> Report --> Gh
    Write -- writes /models and the CODEOWNERS line --> Checkout
    PyPI -- installs --> Action
    Src -- installs --> Action
    Action -- runs --> Base
    Checkout -- commits --> Base
    Base -- base and head --> Check
    Action -- runs --> Report
    Answer -- uploaded alone --> Artifacts
```

A rounded box is a party or an output, a cylinder is a store.

## Checked against the models

| Part or flow here | In the models | Verdict |
|---|---|---|
| drifter check, the local git reader, the core | `data-flow.md`: "CLI way in", "Git reader: local checkout", the `drifter.check` box | matches |
| stdout, exit 0, 1 or 2 | `data-flow.md`: "CLI: the answer as JSON, exit 0, 1 or 2, nothing saved" | matches |
| drifter init and update writing `/models`, init's CODEOWNERS line, and refusing a link | `data-flow.md`: "Who writes /models", whose rows name the refusal; `dependency.md`: "init's CODEOWNERS line" | matches |
| drifter report reading a saved answer | `dependency.md` layer 3: `drifter.report`; `data-flow.md`, the `answer` row: "saved to a file, the input of `drifter report`" | matches |
| drifter.yml and its base step | `dependency.md`: the boxes "GitHub Action, drifter.yml" and "Base step, drifter.action"; `data-flow.md`: the same two, and "Action: drifter report gives the job's result, the answer file uploaded as an artifact" | matches |
| PyPI, drifter's own commit, GITHUB_TOKEN | not drawn; packaging and the token are in `threat-model.md`, T22 and T23 | gap in the models, kept: no model draws the supply chain |
