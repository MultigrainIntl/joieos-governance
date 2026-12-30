# Browser rollout

The workflow under templates is inactive here. Never store administrator tokens in this repository. A merge here does not install protection.

## One private control repository

Use the owner's separate browser to create a private repository named `joieos-owner` on the same personal account with main as default. Keep it outside AI connectors, third-party apps and other writers. Check that only the owner can edit workflows and access the repo. A session acting as the owner can pass identity checks. Stop if access is uncertain.

Copy the reviewed template unchanged to `.github/workflows/owner-rollout.yml` on main there. Check it is the only workflow before adding any secret. It uses no checkout or third-party actions and verifies the pinned Python source before the credential step.

## Pilot

Use a short-lived fine-grained token selected only for the prepared pilot. GitHub's [repository endpoint](https://docs.github.com/en/rest/repos/repos#get-a-repository) requires Contents read and write to see merge settings. The other permissions are Administration read and write for rules, Pull requests read and Metadata read. These permissions exceed what the script writes. Never share the token or paste it into a workflow input. Store it only as the private Actions secret JOIEOS_PILOT.

In Actions choose JoieOS owner rollout, Run workflow, main, pilot. Leave acceptance unchecked. On completion revoke the token and remove the secret. Check the job ran and the summary confirms one repository. A skipped job proves nothing. On failure inspect partial rules before starting a fresh run. Existing rules are never edited or removed.

## Batch

First independently confirm owner-only target creation, rejection of unauthorized builder changes and required review in live testing. Keep the builder away from administrator credentials. Do not extend builder access to perform this rollout.

Only after owner acceptance, use a fresh short-lived token with the same permissions restricted to the 27 eligible projects. Store it only as JOIEOS_BATCH. Choose batch and confirm the live acceptance checkbox. Revoke and remove after use. A repeat uses Run workflow, never Re-run jobs. It reads the pilot again, then checks each eligible project and stops on discrepancies. The final summary checks rules for a reserved target name, including on repositories without that branch. Separate verification of the trusted policy, caller and owner is required before using a new target.

Three projects remain excluded by immutable ID pending a write freeze and deployment reviews. The extra control repository is excluded. Creating it can cause the older command-line inventory check to stop. No default branches, deployments, project files or existing pull requests are changed by this workflow.
