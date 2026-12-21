# Radio Valley Live 1.1.0 for Windows

## Guided Home Assistant setup (Experimental)

Discovery may miss readings. Choose Find devices, select your device and review each field. For Weather and Power, turn on Show readings from other devices only if you know another device supplies a missing reading. Check the device and entity before choosing. Use actual outdoor observations, whole-panel power and current, and totals since local midnight for rain and energy. Never substitute a circuit, a rate or a lifetime total. You can enter a known Home Assistant entity ID below the suggestions. Leave unknown fields blank. Changing the selected device keeps saved and manual entries. Review them before saving.

Run the bundled Offline Setup on Windows x64 with .NET Framework 4.8. Setup verifies and installs its included application files without downloading the app. Optional integrations and update checks may still need a connection. Upgrades keep settings. To reinstall the same version, uninstall the program first and choose to keep your data.

1. Choose Install to start the progress window. It follows the file checks and hands off to the tray when Start now is selected. For this PC only, leave both sharing options clear. To watch on a TV, select **Set up read-only TV sharing**. Leave LAN Admin off. Your TV needs neither a password nor a certificate.
2. Select **Start Radio Valley Live now** or open it from Start later. Installation registers the program. The tray reports whether it is running. On first use, choose a strong password for the **admin** account. Use your existing password after a reinstall.
3. Check the adapter, subnet and HTTP address in **TV sharing**. Choose Yes only for your trusted home network. No skips that adapter. Cancel keeps TV local. Windows can ask permission to create one inbound Private rule for the bundled runtime, selected adapter, local IPv4 address, TCP TV port and matching remote subnet. A matching rule is verified and reused. Leave PowerShell open during verification. The small progress window stays until the viewer responds or a problem is reported. You can minimize it. If a separate generic Windows prompt asks for wider access, decline it. Never enable Public access, change a managed profile or forward a port.
4. Right-click the station icon. When the tray reports TV shared, **Open TV** includes the exact clickable URL. Type that same URL directly on the TV. Anyone on the approved subnet can see the unencrypted display. The saved Admin Guest Mode checkbox alone selects Home or Guest on this HTTP URL: off shows configured Home pages without a password, on hides private content. Turn Guest Mode on before sharing with untrusted peers; do not forward the TV port to the Internet. Old TV bookmarks on the same approved listener return to its normal TV address; old link tokens do not grant access. If an older HTTPS TV profile is still saved, it remains Guest-only until you approve HTTP TV sharing in the tray. Use **Open Admin** on this PC to complete setup.
5. If you decline, Windows policy blocks the rule or no eligible Private adapter exists, use the local viewer and retry **TV sharing** after connecting to a trusted home network. Local defaults are http://127.0.0.1:8780/ for TV and http://127.0.0.1:8781/ for password-protected Admin. Never enter credentials in the TV viewer. If the tray reports a port conflict, check for another running station. Do not stop unrelated programs.
6. **Stop TV sharing** returns TV to this computer and leaves the approved rule in place. The temporary permission check exits before TV starts. Each restart checks the saved adapter and rule again. If Windows cannot confirm access, use **TV sharing** to retry. A mismatch closes sharing.
7. **Change TV port** checks the new local port, removes the old matching TV rule with permission, and starts the new viewer locally. Choose **TV sharing** to approve the new link. An interrupted TV approval is recorded only for cleanup. It never enables sharing. Uninstall also requests removal of the exact TV rule, even if you keep your settings. A denied or conflicting rule stops cleanup. Admin firewall rules are separate.

## Optional Admin sharing

Leave Admin local for TV viewing. To share Admin, select the separate LAN Admin choice in Setup or choose **Admin sharing** in the tray. Confirm the exact Private network and the separate app-only TCP 8781 rule. A new setup generates a unique HTTPS identity on this PC during first-run approval. There is no shared key, certificate upload, root-trust change or certificate installation on other devices.

Open the exact https link from **Open Admin**. A browser may warn because the certificate was issued locally. Compare its SHA-256 fingerprint with **Admin certificate fingerprint** in the tray on the host before signing in. If the fingerprint differs, the browser forbids a connection or you cannot verify the identity, stop and use local Admin. A warning may recur. Never send passwords or Home Assistant tokens through plain HTTP. **Stop Admin sharing** returns Admin to this PC. Existing manually configured trusted HTTPS setups are preserved. Reconfirm Admin sharing after a changed address or certificate expiry. Check both tray statuses after changes. A Windows account unable to inspect firewall policy may need fresh permission. No rule is created silently on startup.

The TV page uses a separate read-only address and no credentials. Direct Tempest setup uses local Admin.

## Windows verification and retry

Leave LAN Admin off for TV sharing. The TV viewer uses HTTP on the selected Private network. The password-protected Admin link stays on this PC. An optional shared Admin requires its own trusted HTTPS setup.

Choosing Yes in TV sharing approves a check of this specific rule. If the current Windows account cannot read the rule or the rule is absent, Windows PowerShell may request elevation. Approve only the prompt you just initiated for this action. A helper checks the exact adapter, address, subnet, program, TV port and Private policy. It can add one missing TV rule and rechecks both policy stores. The elevated TV check exits before serving. The ordinary user process rechecks the effective Private rule and selected adapter without creating another rule. Startup never requests automatic elevation. If your account needs permission again, use TV sharing in the tray.

- **Approval needed or cancelled** — the station uses local access. Retry only on a trusted network with permission.
- **Policy denied** — keep the station local and consult the computer administrator. Do not weaken managed policy.
- **Could not verify** — Windows could not confirm the firewall or the verifier stopped. No unverified access is used.
- **Rule mismatch** — an existing rule or the effective policy differs from the approved scope. Conflicting rules stay untouched.
- **Network changed** — reconnect to the intended Private network before retrying.

The last 32 verification events are recorded in %LOCALAPPDATA%\Radio Valley Live\tv-verification.json as UTC timestamps and fixed status names only. A uac-requested event records the request attempt. It cannot confirm whether a person saw the prompt.

## Direct Tempest

In local Admin, open Direct Tempest and choose Listen for stations. This requests a receive-only test for up to 100 seconds. The app uses the highest priority eligible physical Private home route. If routes tie, choose the Hub network and press Listen again. No eligible route means no listening. Refresh the heard stations and select yours. Cancel listening stops the test. Changing away from Direct Tempest closes reception. Only a previously selected station on a matching network can resume automatically. Forecasts and alerts remain with NWS. No firewall rule is requested for Tempest. Direct Tempest reception on Windows has not been verified with a physical Hub.
