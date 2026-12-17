# Response to the September 10 reviewer feedback

The revision replaces the architecture-only study with **Dependency-Scoped Validation of Reusable Environmental Data Workflows**. The target is a defensible methods-and-evidence contribution; no numerical novelty grade is asserted.

| Reviewer request | Response / evidence |
| --- | --- |
| Correct MCP transport | Corrected text and figure; added `streamable-http` with `sse` retained as an alias. The official SDK integration test exercises discovery, nested schemas, structured output, and tool errors. |
| Disclose arXiv v1 | Disclosed in the manuscript and cover letter. `preprint_changes.md` lists superseded claims; replacement sources are prepared. Posting requires the authors' account and final approval. |
| Add a license | Apache-2.0 was selected on September 11, 2026. The official license text is supplied as LICENSE, all eight first-party package manifests and their lockfile entries identify Apache-2.0, and the manuscript and supplement state the license. |
| Include missing fixtures and identify release | Sanitized `.mcp.json` and required domain artifacts are included in the source manifest and release inputs. Ignore rules expose those artifacts while excluding private settings and historical drafts. A complete source supplement is supplied. Public release remains an author action. |
| Cite close prior work | Adds Park et al., SkillWeaver, SkillOps, ContractSkill, Contract2Tool, lifecycle/drift work, agentgateway/ADK, reliability benchmarks, and dependency-based build systems. The article explicitly attributes inherited mechanisms. |
| Complete declarations | Verified preprint and data/ethics facts are filled. Software licensing and both authors' affiliations and email addresses were confirmed on September 11, 2026. Funding, conflicts, contributions, institutional release, final coauthor approval, and EMNLP status remain explicitly pending author answers. |
| Tighten implementation descriptions | The appendix distinguishes the three intended style signals from ten supported EMA fields, defines the rank proxy, identifies missing persona overrides and planned strategies, and separates legacy text extraction from the new executable workflow path. Handler mounting and legacy A2A compatibility are stated accurately. |
| Add a relevant application | Implements an environmental workflow using 8,592 public EPA observations, independent numerical/provenance labels, and 144 held-out tasks from twelve separate monitors. It does not claim health-decision validity. |
| Replace preprint-only bibliography formatting | The seven identified reasoning/memory works now cite their published venues. URLs may still point to author-accessible copies. The published Reflexion author list is corrected. Rolling protocol documentation is labeled with its consulted revision year, avoiding confusion with launch dates. |
| Run an experiment | Executes seven policies × eight conditions × 144 tasks × three HTTP paths = 24,192 requests. All conditions, raw outputs, setup costs, and replay records are supplied. This is a deterministic systems experiment, not a mocked claim of improved user satisfaction. |

## Main empirical result and limits

Including warmup, selective replay uses 2,451 calibration executions, compared
with 11,634 unconditional and 2,556 global: 78.9% and 4.1% reductions. It preserves
correct answers in the evaluated announced-change conditions. Under undeclared
payload corruption it produces 375 incorrect completed answers; unconditional
replay produces none and refuses affected requests. Repeated failed replay during
outages is also reported. Neither universal superiority nor a correctness
guarantee is claimed.

The contract-gate comparator implements structural field/capability checks. It is
not presented as a complete reproduction of SkillOps or ContractSkill. The
benchmark isolates validation policy in one common runtime. Broader external
framework comparisons and model-inference experiments remain future work.

## Qualifications to the original review

Park et al. provide a close retrieval antecedent, but the equations are not
identical. Planned strategies carry an internal status code 501, which the
orchestrator converts into a failed task response. Repository creation dates do
not alone determine the year of rolling protocol documentation. The duplicated
bullets and unexplained claim-count arithmetic are not treated as separate
findings. These qualifications do not alter the major-revision recommendation.
