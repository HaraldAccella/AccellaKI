# Branch Manifests

Each company branch or department can be represented as a manifest plus local files.

The seed script can push these resources into Open WebUI:

- Knowledge bases from approved Markdown folders.
- Prompts as slash commands.
- Skills as Markdown instruction sets.
- Tools as Python source files.
- Workspace model wrappers that bind the branch prompt, knowledge, skills, and tools.

Recommended pattern:

- One Open WebUI instance for the first pilot.
- One manifest per branch, for example `branches/service/branch.manifest.json`.
- One Knowledge base per branch or subject area.
- One model wrapper per expert, for example `service-ai`.
- Use groups/access grants for branch-level access separation.

Group grants should reference stable group names in manifests, for example `group_name: ai-service`; the seeding script resolves these to Open WebUI group IDs.

Use separate Open WebUI instances only when departments need hard operational isolation, separate admins, separate retention policy, or separate storage.
