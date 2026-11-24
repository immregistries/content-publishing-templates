The shared templates are a copy in `process/`, or in a `_process/` folder
shared by the Topic References in a parent folder; `PROCESS-VERSION.txt`
there records which version. To refresh them, run
`python tools/workspace_process.py "<this folder>"` from a checkout of
content-publishing-templates, or for a shared copy
`python tools/workspace_process.py "<folder that holds _process>" --shared`.
