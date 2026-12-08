# Threat model, layer 1: the CLI and the Action

Question: on an adopter's runner or a developer's machine, what does a PR author's push reach, and what does the tool write?

This page is the closer diagram of TB5 in `threat-model.md`, which holds the scope tables, the threats and the countermeasures. It ranks at level 8, like that page. The GitHub Action, `drifter.yml`, is not built yet: its parts are dashed, and this page is drawn again when it lands.

```mermaid
flowchart TB
    accTitle: Threat model, layer 1: the CLI and the Action
    accDescr: A PR author pushes commits to the adopter's repository. On the runner or a developer's machine, drifter check reads the checkout through the local git reader: the code, the four files in /models and the commits between base and head. The same core as the hosted service judges them and the CLI prints the answer as JSON with exit code 0, 1 or 2. drifter init and drifter update write files into /models, and init also writes a CODEOWNERS line; both refuse, with exit 1 and nothing written, when a path they would write is a symbolic link or a Windows junction. drifter report reads a saved answer file and writes workflow commands to stdout and a job summary to the file GitHub names. Not built yet, and dashed: the Action drifter.yml, which installs drifter from PyPI, runs check and report with the job's GITHUB_TOKEN, and uploads the answer file to the workflow artifact store.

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
        Action["drifter.yml<br/>GITHUB_TOKEN, job permissions<br/>not built yet"]
    end

    PyPI["PyPI<br/>drifter and its dependencies"]
    Artifacts[("Workflow artifact store<br/>not built yet")]

    Author -- pushes commits --> Checkout
    Dev -- runs --> Check
    Dev -- runs --> Write
    Checkout -- code, /models, commits --> Check
    Check --> Out
    Out -- saved to a file --> Answer --> Report --> Gh
    Write -- writes /models and the CODEOWNERS line --> Checkout
    PyPI -. installs .-> Action
    Action -. runs .-> Check
    Action -. runs .-> Report
    Action -. uploads the answer file .-> Artifacts

    style Action stroke-dasharray: 6 4
    style Artifacts stroke-dasharray: 6 4
```

A rounded box is a party or an output, a cylinder is a store, a dashed box or arrow is not built yet.

## Checked against the models

| Part or flow here | In the models | Verdict |
|---|---|---|
| drifter check, the local git reader, the core | `data-flow.md`: "CLI way in", "Git reader: local checkout", the `drifter.check` box | matches |
| stdout, exit 0, 1 or 2 | `data-flow.md`: "CLI: the answer as JSON, exit 0, 1 or 2, nothing saved" | matches |
| drifter init and update writing `/models`, init's CODEOWNERS line, and refusing a link | `data-flow.md`: "Who writes /models", whose rows name the refusal; `dependency.md`: "init's CODEOWNERS line" | matches |
| drifter report reading a saved answer | `dependency.md` layer 3: `drifter.report`; `data-flow.md`, the `answer` row: "saved to a file, the input of `drifter report`" | matches |
| drifter.yml, dashed | `dependency.md`: the box "GitHub Action", "drifter check on push", "Phase 5, not built yet", dashed | matches |
| PyPI, GITHUB_TOKEN, the workflow artifact store | not drawn | gap in the models, to close when the Action is built |
