# Wiz Q Launcher 6.0.7 – Stable

## Highlights
- Mini is the compact default theme for new profiles. Launch and account management are combined; advanced functions remain available in Settings. Existing theme choices are preserved.
- Configurable account/instance table columns, compact window sizing and optional always-on-top mode.
- Steam direct launch with regional endpoints, official patch profiles, session preparation and sanitized external process environment.
- Optional Steam autologin with native login-field detection or a locally calibrated spatial visual signature, verified window/process identity and two consecutive positive observations. Unknown masks do not trigger credential entry.
- Detailed launch progress and rotating launch.log diagnostics without passwords or Steam tickets.
- Named launch method checks and repair.
- Version-specific EXE name for updates initiated by beta.5 or later, SHA256 verification and existing rollback protection.

## Updating and Steam setup
Select the Stable update channel. Updates initiated from older builds may retain the old EXE filename on this transition; manual download uses the correct filename. Existing shortcuts may need to be updated after the rename.

For graphical Steam login masks, start a client, wait for the empty login mask, right-click the running instance and save the mask reference. This enables Steam autologin after confirmation. Recalibrate references from before beta.7. If the screen cannot be recognized, use the confirmed manual input or sign in yourself.

## Validation
Beta.7 Windows build and release workflows succeeded. The maintainer reported repeated successful real-client tests, including the final Steam autologin checks. Other device configurations, regions and graphics settings may behave differently. Stable publication remains subject to the full CI build, tests and packaging.
