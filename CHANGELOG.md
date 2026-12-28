# Changelog

## [1.33.4](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.33.3...v1.33.4) (2026-12-28)


### Bug Fixes

* **diagnostics:** A given-up or failing read says so, and addresses stay out ([5ff167a](https://github.com/Gyang91/ha-miele-at-lan/commit/5ff167abc10f07d80b604168a335c893f9919b66))
* **push:** Count and check only set-up or trusted appliances ([effea84](https://github.com/Gyang91/ha-miele-at-lan/commit/effea84140887e72a11f7bb6604cf02065f5bc08))

## [1.33.3](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.33.2...v1.33.3) (2026-12-21)


### Bug Fixes

* **binary_sensor:** Read Mobile start from RemoteStatus when RemoteEnable is missing ([d3608d7](https://github.com/Gyang91/ha-miele-at-lan/commit/d3608d7e8586af031182978edb09b9a6e25b61b6))
* **fan:** Say that remote control is off when a hood command fails ([8f8cf73](https://github.com/Gyang91/ha-miele-at-lan/commit/8f8cf732bb3e8d10215fd40fcfa141fe3d6287af))
* **services:** Leave serial numbers out of resource dumps ([e9166c1](https://github.com/Gyang91/ha-miele-at-lan/commit/e9166c1a749d89d2c1403af0137c751677903bf0))
* **services:** Refuse programme selection on appliances where it starts a programme ([80e01f5](https://github.com/Gyang91/ha-miele-at-lan/commit/80e01f52a77bfc49e91ee9a99620377b74055d16))

## [1.33.2](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.33.1...v1.33.2) (2026-12-17)


### Bug Fixes

* **push:** A verified push with a Date out of range is no longer lost ([b066a6a](https://github.com/Gyang91/ha-miele-at-lan/commit/b066a6a6d0015c8778a8cfab580e6a51416364b5))

## [1.33.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.33.0...v1.33.1) (2026-12-15)


### Bug Fixes

* **security:** Only count how answers are signed; never refuse one ([0cc4f54](https://github.com/Gyang91/ha-miele-at-lan/commit/0cc4f54811e0efe4c4bf807e09963a9b2e0ecdc5))

## [1.33.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.32.0...v1.33.0) (2026-12-15)


### Features

* **tools:** Find how appliances sign their answers from a packet capture ([1cfded2](https://github.com/Gyang91/ha-miele-at-lan/commit/1cfded25a09d775418c939904e50a1958ca6a2d4))

## [1.32.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.31.0...v1.32.0) (2026-12-15)


### Features

* **security:** Check the signature of the appliance's answers to polls ([6405a9f](https://github.com/Gyang91/ha-miele-at-lan/commit/6405a9fdfcb7b3f0afaf66ffa0ae1b174741c4f8))

## [1.31.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.30.0...v1.31.0) (2026-12-15)


### Features

* **sensor:** Show the extractor speed of KMDA7634 hobs ([67213aa](https://github.com/Gyang91/ha-miele-at-lan/commit/67213aac3ea1493d667dbb241805143c7c6f57f9))
* **sensor:** Show the power level of hob zones in their icon ([e92568f](https://github.com/Gyang91/ha-miele-at-lan/commit/e92568f4b8aa50d547e239211aca693360049ade))


### Bug Fixes

* **push:** Remember which appliances' push signatures are trusted across restarts ([88bc620](https://github.com/Gyang91/ha-miele-at-lan/commit/88bc6209c1125271c6a4b78bead5ed2556a3a33c))

## [1.30.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.29.2...v1.30.0) (2026-12-15)


### Features

* **diagnostics:** Report each optional read, the 2/1585 values, and hide appliance names ([50f330b](https://github.com/Gyang91/ha-miele-at-lan/commit/50f330b9454eaca34e81ffed26cfd2d7625ecec5))


### Bug Fixes

* **push:** Poll after a dropped repeat, and record how far module clocks are off ([b279f11](https://github.com/Gyang91/ha-miele-at-lan/commit/b279f11c5e9c8cf7d79e3a4101e2430572242db9))
* **repairs:** Keep the serial number out of repair issue ids ([07557be](https://github.com/Gyang91/ha-miele-at-lan/commit/07557be82ecf60cace7eba7086235a02f0c56781))
* **repairs:** Remove the old serial-number issue id of an appliance that still fails ([3f25370](https://github.com/Gyang91/ha-miele-at-lan/commit/3f253708eae9bbd2c793020df2d239851a88d6c1))

## [1.29.2](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.29.1...v1.29.2) (2026-12-14)


### Code Refactoring

* **dop2:** Read GenericParameterValue structs in one place ([debff79](https://github.com/Gyang91/ha-miele-at-lan/commit/debff79ac322fbdb180193cb5cb3c8c73a432c52))

## [1.29.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.29.0...v1.29.1) (2026-12-14)


### Bug Fixes

* **setup:** Send the stale-subscription sweep through the appliance's own client ([a0f847f](https://github.com/Gyang91/ha-miele-at-lan/commit/a0f847f79490ba82b32cbc588484aed6b204960d))

## [1.29.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.28.1...v1.29.0) (2026-12-14)


### Features

* **binary_sensor:** Show whether Mobile Start is on for coffee systems ([309d885](https://github.com/Gyang91/ha-miele-at-lan/commit/309d88519f4aea969d31ddcac78f67930c5771fa))


### Bug Fixes

* **sensor:** Read the filter hours of hoods that send a shorter status ([1a403a3](https://github.com/Gyang91/ha-miele-at-lan/commit/1a403a37b748e08a3c7706568d2468932f538e64))
* **sensor:** Read the running programme's energy and water from prog fields 10/11 ([0e7b5a4](https://github.com/Gyang91/ha-miele-at-lan/commit/0e7b5a48286bd44080fbbe6916164f7be5d7a2af))
* **sensor:** Show whole power levels on hobs without half steps ([98f73c8](https://github.com/Gyang91/ha-miele-at-lan/commit/98f73c838627152c330e153a0aaf09b7c7645fe8))

## [1.28.1](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.28.0...v1.28.1) (2026-12-11)


### Bug Fixes

* **polling:** Keep hoods on the one-minute poll while the fan runs ([07350ed](https://github.com/Gyang91/ha-miele-at-lan/commit/07350ed32e09f2f70dba586ee65b08c48188cb76))

## [1.28.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.27.0...v1.28.0) (2026-12-11)


### Features

* **dryer:** Add drying step select and DryCare 40 switch ([41bb09f](https://github.com/Gyang91/ha-miele-at-lan/commit/41bb09f0c4fceb6e58373825a1fb0b517772b40b))
* **select:** Add a dishwasher programme select from the appliance's programme list ([e182ef9](https://github.com/Gyang91/ha-miele-at-lan/commit/e182ef90c4c6250f719854ad7043db1267b0331a))
* **select:** Choose the programme on washing machines and dryers ([2ad65fb](https://github.com/Gyang91/ha-miele-at-lan/commit/2ad65fb2d5ed0172e47643f78b661e32e23141cd))


### Code Refactoring

* **coordinator:** Sort optional-read outcomes in one place ([6fc4603](https://github.com/Gyang91/ha-miele-at-lan/commit/6fc46036b4e0a6ce908189ce4853173f7172b685))

## [1.27.0](https://github.com/Gyang91/ha-miele-at-lan/compare/v1.26.2...v1.27.0) (2026-12-07)


### Features

* **hood:** Show grease and charcoal filter saturation from the hood's own counters ([41d6957](https://github.com/Gyang91/ha-miele-at-lan/commit/41d6957d1585b735efad41d8c93ee7eff5c54d3e))
* **number:** Add target temperature for ovens ([2188dd5](https://github.com/Gyang91/ha-miele-at-lan/commit/2188dd530d0cf4023ca3db6cc76c4e791db6db86))
* **options:** Add a switch to run without push updates, polling only ([5f41446](https://github.com/Gyang91/ha-miele-at-lan/commit/5f41446fba6657225ffb45f11d70f69577252598))
* **sensor:** Add dishwasher notification text and event from DOP2 2/131 ([3b12b87](https://github.com/Gyang91/ha-miele-at-lan/commit/3b12b87f9cb7bf71bdaae08e684b68063abd1e3c))
* **sensor:** Energy and water per programme on old-protocol washers and dishwashers ([cecae08](https://github.com/Gyang91/ha-miele-at-lan/commit/cecae082d60505d3d3946e57690898bfdd6c9f6b))
* **sensor:** Name every oven, microwave and steam oven programme phase from the app ([392a7d2](https://github.com/Gyang91/ha-miele-at-lan/commit/392a7d2c6847343817f0dd14b99c4f717cf1331b))
* **sensor:** Show the energy and water forecast of the selected programme ([915326c](https://github.com/Gyang91/ha-miele-at-lan/commit/915326c53b28a23b2db497bfa8e53f5f01864d29))
* **setup:** Add an appliance that comes back without reloading the household ([94f5934](https://github.com/Gyang91/ha-miele-at-lan/commit/94f59345f4009f221932e19f59e5f69fc71eadd0))
* **setup:** Bring back appliances that setup missed without a manual reload ([39d78c0](https://github.com/Gyang91/ha-miele-at-lan/commit/39d78c0fbb8ef1b235e4e06145bc7e2c304738c1))
* **setup:** Name a wrong appliance clock when it refuses the signed request ([7aedb16](https://github.com/Gyang91/ha-miele-at-lan/commit/7aedb162c0614aca4d3266d4202a551449f5fea2))
* **switch:** Give washing machines and dryers the Power switch ([650bef3](https://github.com/Gyang91/ha-miele-at-lan/commit/650bef359e194a0c590209b81e02aaba720b4cb9))


### Bug Fixes

* **api:** Show a readable reason when the appliance refuses wake or light commands ([a56d1e8](https://github.com/Gyang91/ha-miele-at-lan/commit/a56d1e8034030cfcd854112576eef4c052d15420))
* **button:** Allow Start on a washer or dryer with a delay set at the panel ([e8a19de](https://github.com/Gyang91/ha-miele-at-lan/commit/e8a19de60cc150046ef885d463e60abb6e2e3421))
* **button:** Drop the Wake button from dish warmers ([02e6110](https://github.com/Gyang91/ha-miele-at-lan/commit/02e61105e3ad37b0c0e0ca0481825643979654f0))
* **config-flow:** Describe the no-appliances error for the key form ([c86a9fd](https://github.com/Gyang91/ha-miele-at-lan/commit/c86a9fd64565a09d34977ee98bdc0825869ed568))
* **config-flow:** Say that a listed appliance has its own field instead of calling the line malformed ([006f332](https://github.com/Gyang91/ha-miele-at-lan/commit/006f33273990fc81f358df2e9c8e2d399670b08f))
* **config-flow:** Stop storing the unused refresh token so a login without one no longer aborts ([a911e13](https://github.com/Gyang91/ha-miele-at-lan/commit/a911e13526089ba70e55aa09bd5884baf09f960b))
* **config-flow:** Strip spaces from pasted group id and key ([8359c66](https://github.com/Gyang91/ha-miele-at-lan/commit/8359c66f1d7cdf539b6fd84c45822e0a3071a352))
* **coordinator:** Keep a push that arrives while a poll is in flight ([3c2d396](https://github.com/Gyang91/ha-miele-at-lan/commit/3c2d396104ed933ab25271eca844231f8ce0d681))
* **coordinator:** Keep fridges, freezers and wine cabinets on the slow poll ([be476bb](https://github.com/Gyang91/ha-miele-at-lan/commit/be476bbb91fb2a5d5f7fd7d522b5760e644b9e7c))
* **coordinator:** Stop counting /Ident pushes as state updates ([486ba7b](https://github.com/Gyang91/ha-miele-at-lan/commit/486ba7b992d326c66aaecd3abea706f468af5be5))
* **coordinator:** Stop re-reading a failing hood filter on every poll ([82bda04](https://github.com/Gyang91/ha-miele-at-lan/commit/82bda041f5a78d1ca17994b760069e7462bfe030))
* **coordinator:** Stop re-reading a failing Wi-Fi status on every poll ([29e3e53](https://github.com/Gyang91/ha-miele-at-lan/commit/29e3e531d4c385731fbe5d07e852bcc94d95a393))
* **dishwasher:** Name 35 more programmes the app knows, regional and older ones ([4b11793](https://github.com/Gyang91/ha-miele-at-lan/commit/4b117937144635ab4a40242a17eb23c96e9f821c))
* **dishwasher:** Name the North American G7000 programmes ([d6a3bbd](https://github.com/Gyang91/ha-miele-at-lan/commit/d6a3bbd258f593501f7eaab2772558bb70248d5a))
* **entities:** Create no TwinDos entities on tumble dryers ([02e0b57](https://github.com/Gyang91/ha-miele-at-lan/commit/02e0b5776329a3fc1024dedf637f2830d2e0d3ad))
* **entities:** Log why a value could not be read instead of hiding the error ([747188e](https://github.com/Gyang91/ha-miele-at-lan/commit/747188e73c25a817c27989cb48492d71ce04b1f0))
* **entities:** Treat the reserved Status 0 like a missing status ([74346f3](https://github.com/Gyang91/ha-miele-at-lan/commit/74346f3674dff7d7230c99863db035776da2cae5))
* **hob:** Drop the extractor fan that cannot be switched, keep the speed sensor ([c122560](https://github.com/Gyang91/ha-miele-at-lan/commit/c1225608cb84e678e7cc379e27f17d3e68d38c00))
* **options:** Describe what the push updates switch is for ([f2f12e8](https://github.com/Gyang91/ha-miele-at-lan/commit/f2f12e893dabf38b8b0a9df7cfe3422bfc6b5db6))
* **oven:** Cavity and core temperature from ExtendedState on old-protocol ovens ([68a6715](https://github.com/Gyang91/ha-miele-at-lan/commit/68a67153b8eaccdf0b7922e6a3c8047d3c8ef6bd))
* **oven:** End a timed programme with the stop the oven offers ([43d259e](https://github.com/Gyang91/ha-miele-at-lan/commit/43d259e4321cdf38a2e7a92f272f16ba3c1bb8f6))
* **repairs:** Name the appliance in the setup repair issue and raise it only when it helps ([1784a10](https://github.com/Gyang91/ha-miele-at-lan/commit/1784a1053968ee43e1fd06917764cd465be22c11))
* **sensor:** Give appliances of an unmapped type the sensors every appliance has ([728ac43](https://github.com/Gyang91/ha-miele-at-lan/commit/728ac439aba9e5f0dea5a0172e68956c99407b73))
* **sensor:** Keep lifetime energy and water after a restart while the washer sleeps ([6e9df66](https://github.com/Gyang91/ha-miele-at-lan/commit/6e9df66059a9a3eaed82213b95f0b653fd242423))
* **sensor:** Keep the forecast sensors after a restart while the appliance sleeps ([f7bd98c](https://github.com/Gyang91/ha-miele-at-lan/commit/f7bd98c0f187386f98dbd9c4ce6c12d98650eddd))
* **sensor:** Name oven and dishwasher programmes by protocol generation, as the app does ([5b6d6cd](https://github.com/Gyang91/ha-miele-at-lan/commit/5b6d6cdd7401fcf06d9d7bdbdc387db9febeaa84))
* **sensor:** Name washer and dryer programmes by protocol generation, as the app does ([4ab8a9a](https://github.com/Gyang91/ha-miele-at-lan/commit/4ab8a9a3101bab1b2efa555c2e30d7c5abd7b32a))
* **setup:** Hint at other households even when another entry is set up for them ([e559400](https://github.com/Gyang91/ha-miele-at-lan/commit/e5594008dda261c59c477731bd64d61c968b5fc5))
* **setup:** Hint at other households on the LAN instead of guessing per appliance ([88d3907](https://github.com/Gyang91/ha-miele-at-lan/commit/88d3907e89ef015d27c6fa5e644274072587f03b))
* **setup:** Release the listener and clients when setup fails or is cancelled ([a1978f6](https://github.com/Gyang91/ha-miele-at-lan/commit/a1978f62451a133bfabf3bf43bc1f265582bbc1b))
* **setup:** Remove push registrations faster when the integration is deleted ([d220657](https://github.com/Gyang91/ha-miele-at-lan/commit/d220657189c56ed74779473255ec5617dd702c8d))
* **setup:** Retry setup when no appliance answers at startup ([263778b](https://github.com/Gyang91/ha-miele-at-lan/commit/263778b8b0a24dde14da69681df54de71ce3011e))
* **setup:** Say to reload after switching off push for a busy port ([d270095](https://github.com/Gyang91/ha-miele-at-lan/commit/d270095fb976aca631a85a4f1b16d5f8547657b9))
* **setup:** Set up appliances that only have a static IP ([e0ecb21](https://github.com/Gyang91/ha-miele-at-lan/commit/e0ecb211e4f4cb80ac30e8687349854ee10ad68e))
* **setup:** Tell the user how to free a busy push listener port ([6e6ea7a](https://github.com/Gyang91/ha-miele-at-lan/commit/6e6ea7a93108b213325c2027a27bd2be86c54219))
* **setup:** Withdraw the network announcement when the listener port cannot be bound ([f4fa5ca](https://github.com/Gyang91/ha-miele-at-lan/commit/f4fa5ca71c5e1f69cba7b4b2f41d27ae5655a702))
* **switch:** Keep trying to switch an appliance on for as long as the app does ([2182cda](https://github.com/Gyang91/ha-miele-at-lan/commit/2182cda27207cc75c5ae68e0a547498880fad647))
* **switch:** Show an error when an older dish warmer or coffee machine refuses the power command ([f0577a6](https://github.com/Gyang91/ha-miele-at-lan/commit/f0577a661a0cda33cd0429f7a8f1bfa801931336))
* **tools:** Reject group id and key that are not hex before sending ([3684c86](https://github.com/Gyang91/ha-miele-at-lan/commit/3684c86c050cfe40bb202a94950fc380be729ece))
* **transport:** Build the signed Date header independent of the system locale ([93c1df3](https://github.com/Gyang91/ha-miele-at-lan/commit/93c1df315d2dc4a157e0dfbdbc441375b4aa22ae))
* **transport:** Report an answer that cannot be decrypted as a parse error ([e39454b](https://github.com/Gyang91/ha-miele-at-lan/commit/e39454b99f415cf33fb737be5c48dc79b7a91003))
* **transport:** Sign with the appliance's own time when its clock runs ahead ([b4c74e7](https://github.com/Gyang91/ha-miele-at-lan/commit/b4c74e77acbb3794b334db33ec3c0b5bc3d4cbbf))
* **transport:** Trust the appliance's time only once a request signed with it is accepted ([b59553f](https://github.com/Gyang91/ha-miele-at-lan/commit/b59553fa062d59605a0ee14aac402e1f076d40b8))


### Code Refactoring

* **api:** Map network failures of every command in one place ([cad7d19](https://github.com/Gyang91/ha-miele-at-lan/commit/cad7d19a59ecc41050206f6196b1b8aa33e8677a))
* **api:** Send unwrapped requests through a public client method instead of the raw escape hatch ([0707039](https://github.com/Gyang91/ha-miele-at-lan/commit/07070397a9a802d541bc656362338244ff24d95a))
* **coordinator:** Keep polled /State in the shape the appliance sends ([0d49a29](https://github.com/Gyang91/ha-miele-at-lan/commit/0d49a2971e10a1c6f0cabd69018fbdbcb8549982))
* **entity:** Build unique ids and look up registered entities in one place ([6360105](https://github.com/Gyang91/ha-miele-at-lan/commit/6360105dc946f30c2a9f3ebfeed2963a71edc01e))
* Remove unused imports ([17e9dfb](https://github.com/Gyang91/ha-miele-at-lan/commit/17e9dfbb043b0cd05be478698e0f080b40e654a3))
* **sensor:** Gate cycle sensors through one helper ([2200588](https://github.com/Gyang91/ha-miele-at-lan/commit/22005883f066d78ac03bb5dbade8a1e183078d8e))
* **sensor:** Read the program start and end time from the sensor module's clock ([0c0cc73](https://github.com/Gyang91/ha-miele-at-lan/commit/0c0cc7344a3f1e51a043c32b481166b5e6905ca2))
* **sensor:** Remove programme tables and texts no appliance can reach ([0d6342a](https://github.com/Gyang91/ha-miele-at-lan/commit/0d6342a90eebd5e2c87c9b867a7e480598a0cce9))
* **transport:** Sign and send requests without the asyncmiele library and accept any device listing object ([af9d533](https://github.com/Gyang91/ha-miele-at-lan/commit/af9d53332b3e44793945cc1af805fffa80e18269))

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
