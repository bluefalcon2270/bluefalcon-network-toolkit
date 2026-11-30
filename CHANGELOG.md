# Changelog

All notable changes to the BlueFalcon Network Toolkit project will be documented in this file.

## [v2.8] - 2026-12-01
### Fixed
- Fixed Windows Taskbar, Alt+Tab, Title Bar, and popup dialog icons by registering `AppUserModelID` before window initialization, applying default `iconbitmap`, and sending DPI-aware Win32 `WM_SETICON` messages using `icon.ico`.

## [v2.7] - 2026-12-01
### Changed
- Set `TCP-L7` with Port `22` (SSH) as the default Latency Scanner configuration for out-of-the-box fresh VPS testing.
- Replaced silent broad exception handlers in `core.py` with debug-level logging for unexpected errors.
- Cleaned up the YouTube section in `README.md` by removing the outdated "coming soon" placeholder.
### Fixed
- Fixed `TCP-L7` latency calculation in `core.py` returning local TCP handshake times (~1ms on TUN/proxy VPNs like Happ) instead of actual Layer-7 response times across SSH, TLS, and HTTP probes.
- Fixed DNS Benchmark `tcp_test` in `core.py` reporting fake ~1ms TCP connect times on TUN/proxy VPNs by verifying real TLS `ClientHello` responses on port 443.
- Fixed a duplicate `ip_list.append()` call in `config_manager.py`.

## [v2.6] - 2026-08-23
### Added
- Added a collapsible gallery in README.md to neatly display multiple toolkit screenshots.

## [v2.5] - 2026-08-23
### Changed
- Removed the top header from the Profile Manager tab to maximize the text box height.
- Appended "Network" to the primary sidebar navigation header for consistency.

## [v2.4] - 2026-08-23
### Fixed
- Fixed an internal naming inconsistency where the UI and main Python class referred to the app as `Ultimate Network Toolkit` instead of `BlueFalcon Network Toolkit`.

## [v2.3] - 2026-08-23
### Changed
- Standardized project name, README, and common files structure.

## [v2.2] - 2026-08-22
### Added
- Implemented a unified `TCP-L7` test for the Latency Scanner to bypass DPI (Deep Packet Inspection). It connects and waits for a proactive application banner (like SSH) and, if it times out, automatically sends an HTTP GET request to provoke a response. This accurately verifies that the application layer is accessible, defeating DPI systems that fake TCP SYN-ACK responses.

## [v2.1] - 2026-08-09
### Added
- Added a `Timeout(ms)` setting to the Domain tab (defaulting to 1000ms), giving users full control over when to skip unresponsive DNS queries.
### Changed
- Improved the Latency tab UI: the `Port:` input field is now dynamically hidden entirely when the `ICMP` protocol is selected, making the toolbar much cleaner.

## [v2.0] - 2026-08-09
### Added
- Added a live progress indicator to the DNS tab (`Progress: X/Total`) that updates in real-time alongside the "Start Test" button.
- Upgraded the DNS "Status" column into a "Success" column to directly show the success rate (e.g., `10/12`) for each DNS server instead of a generic fraction.
### Fixed
- Fixed the "Copy IPs" button on the Domain tab that was previously copying an empty string; it now correctly exports all discovered IPs.
- Fixed a bug in the DNS tab where the "Sort" button crashed in the background when trying to sort success fraction text mathematically. The table now flawlessly sorts by highest success rate, followed by lowest average ping.
- Updated the "GitHub" link in the About tab to correctly route to the new `BlueFalcon-NTK` repository address.

## [v1.9] - 2026-08-09
### Fixed
- Fixed an oversight where the hardcoded SVG Version badge in `README.md` was left outdated at `v1.6`.

## [v1.8] - 2026-08-09
### Fixed
- Fixed an instant crash in the DNS scanner (`_tkinter.TclError`) that occurred when a user profile contained duplicate DNS IP addresses.
### Added
- Upgraded the Profile Manager with intelligent deduplication: When saving profiles, the app now automatically filters duplicate IPs/Domains. If duplicates exist with different alias names, the manager automatically combines their names to preserve all context.

## [v1.7] - 2026-08-09
### Changed
- Cleaned up repository tracking: Removed the obsolete `config_default.txt` file and added rules to ignore local `.agents` configurations and user-specific `Profile.txt` data from being pushed to GitHub.

## [v1.6] - 2026-08-09
### Fixed
- Fixed broken repository links in the `README.md` file.
### Added
- Added an official MIT License file to the repository.

## [v1.5] - 2026-08-09
### Changed
- Restructured `README.md` layout to use center-aligned headers, a professional badge array, and organized sections for better readability.

## [v1.4] - 2026-08-09
### Added
- Embedded high-quality application screenshot into the `README.md` to improve GitHub repository presentation.

## [v1.3] - 2026-08-09
### Changed
- Improved sidebar logo typography by centering the text, increasing the title font size, and applying a cyan accent color to the subtitle.

## [v1.2] - 2026-08-09
### Changed
- Standardized all UI timeout inputs to use milliseconds (ms).
- Set default timeout configurations to 1000ms across all modules.
- Set default worker thread counts to 1000 for maximum out-of-the-box concurrency.
- Fixed an internal bottleneck limiting the maximum number of thread pool workers.

## [v1.1] - 2026-08-09
### Changed
- Refactored the Profile Manager into a streamlined single-file system (`Profile.txt`).
- Dropped multiple-profile switching in favor of a simpler workflow.
- Updated default configuration templates to include comprehensive DNS servers and common domains.
- Updated internal UI layout for the Profiles tab: added "Open Profile File" and "Reset to Default" buttons.
- Updated application branding to "BlueFalcon NTK".

## [v1.0] - 2026-08-08
### Added
- Initial release merging "Network Toolkit" and "DNS Benchmark Pro" into a single, unified suite.
- Material Design 3 UI overhaul.
- Asynchronous core processing for ICMP, TCP, and DNS scanning.
