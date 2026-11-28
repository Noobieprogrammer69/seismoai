# Responsibilities and ownership

Shared requirements live in root `AGENTS.md`; role instructions link there rather than replacing scientific safeguards.

|Role|Responsibility|Reusable instructions|
|---|---|---|
|Atlas|Prioritization, dependency coordination, integration and progress|[atlas](roles/atlas.md)|
|Pixel|Frontend, readability, themes and rendered accessibility|[pixel](roles/pixel.md)|
|Core|FastAPI, SQLAlchemy, safe migrations and indexed APIs|[core](roles/core.md)|
|Terra|MapLibre globe, real geology, Street imagery and distances|[terra](roles/terra.md)|
|Nexus|Authorized data, quality, provenance and resumable acquisition|[nexus](roles/nexus.md)|
|Neural|Actual models, calibration and controlled ML/DL experiments|[neural](roles/neural.md)|
|Seismo|Scientific methodology, uncertainty and interpretation review|[seismo](roles/seismo.md)|
|Sentinel|Independent tests, regression checks and review|[sentinel](roles/sentinel.md)|
|Forge|Resources, private infrastructure, security and recovery|[forge](roles/forge.md)|

Scientific changes require Seismo review in addition to implementation tests; set `scientific_review_required: true` on their task. Model promotion still requires the user's explicit approval and appropriate fresh evidence. Roles are software research responsibilities, not licenses or independent scientific authorities.

Project native agent templates deliberately do not select models, reasoning effort, providers or permissions. They inherit the parent configuration. Current documentation defines standalone TOMLs with `name`, `description`, `developer_instructions`; supported optional settings are not invented. The templates are staged until protected directory installation is possible. Ordinary CLI/Office prompts can already instruct a real session to read the matching role file.
