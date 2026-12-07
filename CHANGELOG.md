# Changelog

## [1.26.2](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.26.1...v1.26.2) (2026-12-07)


### Code Refactoring

* **config-flow:** Drop the unreachable zeroconf confirm step ([9baaf36](https://github.com/Gyang91/ha-miele-at-lan/commit/9baaf366a0626712fbaf972c736db147c55baa21))
* Remove code nothing calls ([591f3f5](https://github.com/Gyang91/ha-miele-at-lan/commit/591f3f589ceeded1ea893819e04898ef5cb03508))

## [1.26.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.26.0...v1.26.1) (2026-12-07)


### Bug Fixes

* **cooling:** Show both super modes at status 146 and no temperature for a switched-off zone ([ce56158](https://github.com/Gyang91/ha-miele-at-lan/commit/ce56158b3bff1f57bb519b4c6281ae5eccaefb00))
* **device:** Show the appliance's IP address on its device card ([9122250](https://github.com/Gyang91/ha-miele-at-lan/commit/91222507c3c676dbe9b0340d6e6205d2fb93cebf))
* **dryer:** Show drying step 7 as Hygiene dry on dryers with the newer protocol ([2c52012](https://github.com/Gyang91/ha-miele-at-lan/commit/2c520129b83f2ea708a5f6a5ee64a6ccc2bd466f))
* **hob:** Read zone timers of an hour or more correctly ([2f04667](https://github.com/Gyang91/ha-miele-at-lan/commit/2f04667039218bbdc4de4fd56bc14f91243ffa1c))
* **sensor:** Show oven searing and the finished steam oven programme the way the app does ([128fa75](https://github.com/Gyang91/ha-miele-at-lan/commit/128fa759d92728e6a7dabd465efb0b466f0e39a5))
* **sensor:** Treat negative time values as unknown ([e9e1acb](https://github.com/Gyang91/ha-miele-at-lan/commit/e9e1acb02390b8c34031af900072d3dc36788f04))
* **switch:** Switch warming drawers and coffee machines on the older protocol the way the app does ([ba9f9f4](https://github.com/Gyang91/ha-miele-at-lan/commit/ba9f9f42e248e032a2fa60cde612387db298d478))
* **washer:** Name 20 more programmes the app knows ([4b76aaf](https://github.com/Gyang91/ha-miele-at-lan/commit/4b76aaf54031d9cd94b9a9e4c6fda91702b8c28b))

## [1.26.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.25.0...v1.26.0) (2026-11-30)


### Features

* **cloud:** Add the other 16 importer countries to cloud pairing ([f59a817](https://github.com/Gyang91/ha-miele-at-lan/commit/f59a81709db117c17e18f5bdff284c02af47f571))


### Bug Fixes

* **coordinator:** Log an unreachable appliance once, not on every failed poll ([d6e6f7e](https://github.com/Gyang91/ha-miele-at-lan/commit/d6e6f7e4747c1683d7024d7bc946cfa1fee239ee))


### Performance

* **coordinator:** Leave the optional reads out of the first refresh ([2424969](https://github.com/Gyang91/ha-miele-at-lan/commit/2424969e34f38e9c92a2a6e48dc51602d8860ae7))
* **setup:** Set up faster when appliances are slow to answer ([3524bb3](https://github.com/Gyang91/ha-miele-at-lan/commit/3524bb39cec7f05f6937c387745e4d6f36184346))

## [1.25.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.24.0...v1.25.0) (2026-11-30)


### Features

* **setup:** Advertise the address that faces the appliances mDNS found ([9f923bc](https://github.com/Gyang91/ha-miele-at-lan/commit/9f923bcc9e9c3801608bcabafb6a1ed5b10b295d))


### Bug Fixes

* **tools:** Skip importer countries in the country table check ([7c27f60](https://github.com/Gyang91/ha-miele-at-lan/commit/7c27f605af42cb01eddc7eeae68b03569a1cc74e))

## [1.24.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.23.3...v1.24.0) (2026-11-29)


### Features

* **push:** Ignore pushes whose signature does not verify ([3bf178b](https://github.com/Gyang91/ha-miele-at-lan/commit/3bf178b4f9df6d94075988a984268c5f85a94628))

## [1.23.3](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.23.2...v1.23.3) (2026-11-29)


### Bug Fixes

* Remember where each appliance was reached, in one place ([ea92834](https://github.com/Gyang91/ha-miele-at-lan/commit/ea9283495a1aca45cf1d46f1218715d24530740b))

## [1.23.2](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.23.1...v1.23.2) (2026-11-29)


### Bug Fixes

* **diagnostics:** Remove the serial numbers an appliance's own /Ident carries ([c427f3e](https://github.com/Gyang91/ha-miele-at-lan/commit/c427f3e9c62a8dbece880b316384025c5b10af9a))

## [1.23.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.23.0...v1.23.1) (2026-11-29)


### Bug Fixes

* Set up an appliance that was asleep at startup once it is back ([94c9291](https://github.com/Gyang91/ha-miele-at-lan/commit/94c9291227df6e3c59343b43863883dcfcad7baf))

## [1.23.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.22.0...v1.23.0) (2026-11-28)


### Features

* **diagnostics:** Download diagnostics, with every secret removed ([0ef80c5](https://github.com/Gyang91/ha-miele-at-lan/commit/0ef80c5810d35867746e2da292f17c91e68818be))
* **push:** Record which signature form each push matches ([c790aca](https://github.com/Gyang91/ha-miele-at-lan/commit/c790aca084ca95ca2bc01844cb2f69152ed0f8e4))

## [1.22.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.21.3...v1.22.0) (2026-11-28)


### Features

* **cloud:** Add Israel to the cloud pairing countries ([bfe3d4f](https://github.com/Gyang91/ha-miele-at-lan/commit/bfe3d4ff87af894130fd090b0d3ab77b32bf7966))
* **discovery:** Find semi-professional appliances announced as _mielesemiprof._tcp ([a3f6d0a](https://github.com/Gyang91/ha-miele-at-lan/commit/a3f6d0a12f70a2a158c2a37b620e4eac3920dee5))
* **enums:** Add programme names for the H6860BP, the DGC 6860 D and the TMR840WP ([f5284e0](https://github.com/Gyang91/ha-miele-at-lan/commit/f5284e0b23e871d0bc7d9e381b9821bbb8600b85))
* **fan:** Add the second boost level on hoods that have one ([fba2ca0](https://github.com/Gyang91/ha-miele-at-lan/commit/fba2ca0a62fe9138d2af3a821417cadeee2fdd16))
* **light:** Dim the hood light on hoods that report a dimmable light ([6d3eb55](https://github.com/Gyang91/ha-miele-at-lan/commit/6d3eb55d88011325d2f64dac66e0571791ba7f08))
* **sensor:** Read the hours of operation on washers and dryers ([0bd66d1](https://github.com/Gyang91/ha-miele-at-lan/commit/0bd66d1855ed36e66ea95d20d0d6237ba58afb6b))


### Bug Fixes

* **config_flow:** Never offer a Home Assistant push listener as a new appliance ([ccc39fe](https://github.com/Gyang91/ha-miele-at-lan/commit/ccc39fe473896e11a8fc4780205cd5a9f886eff2))
* **sensor:** Name the standby state in which the appliance cannot be switched on ([9d9d7ec](https://github.com/Gyang91/ha-miele-at-lan/commit/9d9d7ecb9bf5d9664d5d4e03712b63d137c1c955))
* **services:** Refuse a programme selection while the appliance is not on or programmed ([3fdd060](https://github.com/Gyang91/ha-miele-at-lan/commit/3fdd06016914ca88c460d1bb2cf3aeea3d8ac730))
* **setup:** Clean up on appliances found over mDNS when the integration is removed ([25332f7](https://github.com/Gyang91/ha-miele-at-lan/commit/25332f7a0b4923a2ab3bc08e7f10c0f50ec82124))


### Code Refactoring

* **api:** Remove the unused write for hood settings ([a307d10](https://github.com/Gyang91/ha-miele-at-lan/commit/a307d108428e5192203c7e77cee81a8e8c1f64f4))
* **setup:** Use Home Assistant's shared HTTP session ([372fc05](https://github.com/Gyang91/ha-miele-at-lan/commit/372fc05ec2a25415c5c969bfe38d20d79495f082))

## [1.21.3](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.21.2...v1.21.3) (2026-11-28)


### Bug Fixes

* **cloud:** Stop storing and renewing the Miele cloud refresh token ([e829376](https://github.com/Gyang91/ha-miele-at-lan/commit/e82937632be5a947262868ef40eefe61f698d327))
* Stop entry removal waiting on an appliance that does not answer ([6909433](https://github.com/Gyang91/ha-miele-at-lan/commit/6909433d8cc93d12a9348f52c87cb246b21866ca))

## [1.21.2](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.21.1...v1.21.2) (2026-11-25)


### Bug Fixes

* **binary_sensor:** Ignore the dishwasher's 2/1585 door state while it is off ([092068a](https://github.com/Gyang91/ha-miele-at-lan/commit/092068aa3b973ad4299a57efa8c3591eee5fbd2f))
* **cloud:** Import asyncio for the OIDC endpoint lookup ([149ab9a](https://github.com/Gyang91/ha-miele-at-lan/commit/149ab9aa0ad958039db6df06437b3bdcca87e7e1))
* **cloud:** Use the sales company's own login endpoint where it is not on the MAP gateway ([710185c](https://github.com/Gyang91/ha-miele-at-lan/commit/710185ce999a8d15023f4e70ac53ee5018437780))
* **enrollment:** Retry the signed appliance probe and probe discovered appliances concurrently ([eacfb52](https://github.com/Gyang91/ha-miele-at-lan/commit/eacfb52b0991d9ba30babb440773e39fd7a792d0))
* **sensor:** Hold the finish time through a one-minute wobble ([08ed6c9](https://github.com/Gyang91/ha-miele-at-lan/commit/08ed6c9d7c125b6bba9196c90b33e1e54c7f9715))
* **tools:** Stop reporting success on HTTP 403 during commissioning ([8b04a36](https://github.com/Gyang91/ha-miele-at-lan/commit/8b04a36eb7950dfdfcb125b40157a8fcc83730ac))

## [1.21.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.21.0...v1.21.1) (2026-11-16)


### Bug Fixes

* **api:** Report /State writes the appliance rejects with a Failure entry ([0fc43c9](https://github.com/Gyang91/ha-miele-at-lan/commit/0fc43c909b506d70de01ca8011604d6df55b4a81))

## [1.21.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.20.1...v1.21.0) (2026-11-16)


### Features

* **enums:** Name more programme ids and phases and add a shared model_name helper ([60c5a07](https://github.com/Gyang91/ha-miele-at-lan/commit/60c5a07f975c6285d4e7d7f2edb05fd1d7db088f))
* **sensor:** Add programme progress and finish time sensors for cycle appliances ([3916567](https://github.com/Gyang91/ha-miele-at-lan/commit/39165673594f6c8561c78d3ea267644c7018604b))
* **services:** Add an experimental select_program service writing DOP2 2/1577 ([8679853](https://github.com/Gyang91/ha-miele-at-lan/commit/867985356c36b716ebc7f238a22bbd9433f8da76))


### Bug Fixes

* **api:** Cut DOP2 responses at their declared length instead of stripping trailing 0x20 data bytes ([2bec637](https://github.com/Gyang91/ha-miele-at-lan/commit/2bec63787c9e7addc81bbe0f17619533d4f9df11))
* **coordinator:** Poll fast again when the push channel goes quiet mid-programme ([92fac01](https://github.com/Gyang91/ha-miele-at-lan/commit/92fac010df83373b8098d4acd972be6997d75bf2))
* **enums:** Name dishwasher phases 1802-1811 incl. AutoOpen and dryer phase 525 hygiene ([6d238f6](https://github.com/Gyang91/ha-miele-at-lan/commit/6d238f6e7c96a7d5df7f50b5d81c7d1142adf407))
* **enums:** Name dishwasher programmes 206 Hygiene and 208 SolarSave ([10713d0](https://github.com/Gyang91/ha-miele-at-lan/commit/10713d04e6b56c2292fcebbeab88c612a180cf5f))
* **sensor:** Add DOP2 and device-context entities when their data first arrives after setup ([228bcfe](https://github.com/Gyang91/ha-miele-at-lan/commit/228bcfeb7e27dda3bfa1b6269951ac73cd4ad8cf))
* **sensor:** Label Status 144 default and 145 locked instead of unknown ([7044fd1](https://github.com/Gyang91/ha-miele-at-lan/commit/7044fd1792570964135131d32df23c4e6ae90678))
* **sensor:** Translate the push status states ([8f60e14](https://github.com/Gyang91/ha-miele-at-lan/commit/8f60e145a4eab06095454398374571a7896db602))
* **sensor:** Treat Status 10 (idle) as idle so stale programme data is hidden and polling stays slow ([4588241](https://github.com/Gyang91/ha-miele-at-lan/commit/4588241630849b290ebfce652ba1d5134eab1b17))
* **services:** Name and describe the dump REST resource action ([783afe9](https://github.com/Gyang91/ha-miele-at-lan/commit/783afe9807902a20d9b5b9a76687333063203e96))
* **switch:** Show the power switch off for failure and not-connected appliances, unknown without a status ([ddba8d0](https://github.com/Gyang91/ha-miele-at-lan/commit/ddba8d0815b6784d19fc9de7e5f49a863458e730))
* **tools:** Save provisioning keys to a gitignored keys.yaml by default ([d05b106](https://github.com/Gyang91/ha-miele-at-lan/commit/d05b1061a001d6c593205bcf274c86db98afc447))

## [1.20.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.20.0...v1.20.1) (2026-11-12)


### Bug Fixes

* scope Gitleaks exception to historical false positives ([f98417c](https://github.com/Gyang91/ha-miele-at-lan/commit/f98417ca91db48b4e2a5de8486e315dc7b0788fb))

## [1.20.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.19.0...v1.20.0) (2026-11-09)


### Features

* **switch:** Add the power switch for tumble dryers ([7d90915](https://github.com/Gyang91/ha-miele-at-lan/commit/7d90915f2957ec54e2ff086ceb18c1439d4e8a1f))

## [1.19.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.18.1...v1.19.0) (2026-11-09)


### Features

* **sensor:** Add energy and water consumption of the running program ([276cdca](https://github.com/Gyang91/ha-miele-at-lan/commit/276cdcab66c1ed8a4684c8b590f5c684ea4ed840))
* **sensor:** Add lifetime energy and water consumption from DOP2 2/1585 ([68b8729](https://github.com/Gyang91/ha-miele-at-lan/commit/68b8729a256e1a3b398ec78eb880e26d2864691b))

## [1.18.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.18.0...v1.18.1) (2026-11-09)


### Bug Fixes

* **coordinator:** Keep polling while an appliance pushes ([99bf9ae](https://github.com/Gyang91/ha-miele-at-lan/commit/99bf9ae0bd26989ab993558a850d6dd3e5d0d13f))
* **sensor:** Add 2/1585 entities once the appliance first answers ([c872088](https://github.com/Gyang91/ha-miele-at-lan/commit/c87208899f7c26e00f83ab7769d2c5100fbf3930))

## [1.18.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.17.1-fork.1...v1.18.0) (2026-11-09)


### Features

* **sensor:** Add program start and end times and a Smart Grid flag ([8a32562](https://github.com/Gyang91/ha-miele-at-lan/commit/8a325622646358b871c1e1b84d6aba8a67c8cc3a))


### Bug Fixes

* **api:** Report dropped connections readably and send one request at a time ([b9d0ecc](https://github.com/Gyang91/ha-miele-at-lan/commit/b9d0ecc6e07d20f270fab81eb2d8a7baabcfc0eb))
* **sensor:** Create TwinDos entities for washers only ([5c53986](https://github.com/Gyang91/ha-miele-at-lan/commit/5c5398608b26dc544113b6303eb0a51f9a612061))


### Code Refactoring

* Keep per-entry state in a typed entry.runtime_data ([bd9436e](https://github.com/Gyang91/ha-miele-at-lan/commit/bd9436e7978bd5ef7904a438ee11cd956728950f))

## [1.17.1-fork.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.17.1...v1.17.1-fork.1) (2026-11-09)


### Bug Fixes

* **coordinator:** Never wake the appliance for the background device-context read ([8fc8644](https://github.com/Gyang91/ha-miele-at-lan/commit/8fc86448e78d08a5cf8488d8bb70472a3b7749f4))


### Miscellaneous

* Release 1.17.1-fork.1 ([66c0f72](https://github.com/Gyang91/ha-miele-at-lan/commit/66c0f721be74a9a0cb43d805451c912783d7340c))
