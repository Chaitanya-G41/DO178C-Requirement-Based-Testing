# Pilot module decision

Approved first pilot: vendored ArduPilot `libraries/AP_Math`, revision `321896137f54315a77b847999ed5cfbc343fd7e4`, beginning with `Vector2::segment_intersection`. The project owner confirmed this choice on 24 November 2026.

Next target after the AP_Math pilot: ArduPilot `AP_Arming`. Its exact source revision, scope, specification evidence, dependencies, and harness feasibility will be assessed before that second run.

Reasons:

- Bounded mathematical interface with concrete vector inputs and observable Boolean/intersection outputs.
- Existing interface comments and upstream unit tests provide inspectable context.
- The main intersection decision has four independently identifiable Boolean conditions, making it useful for the later Agent 2 MC/DC exercise.
- Much smaller dependency surface than flight-mode, arming, navigation, or estimator subsystems.
- The wider `Vector2`, polygon, control and geometry interfaces may support a 15–20 requirement pilot if—and only if—adequate independent documentation is located and human reviewers accept the drafts.

Material limitation: the vendored slice contains code comments and tests, but no strong independent system/design specification for every behavior. Source and existing tests must remain `implementation_context` or `test_context`, not silently become intended requirements. Any behavior lacking authoritative or approved interface evidence must be marked `clarification_required`. If reviewers require stronger specification independence, a better-documented subsystem or approved project design document should replace this choice.

Module selection does not approve any individual requirement or test. No real pilot requirement has been approved or generated yet; each EARS draft still needs its own human review.
