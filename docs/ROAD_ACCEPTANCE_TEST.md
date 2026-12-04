# Road acceptance test: approach, missed turn, recovery and completion

This is the first test of the app on real roads with the phone's own GPS. Every earlier recovery pass used synthetic positions, in the simulator or on the phone. A simulator pass does not show that guidance works on real roads, that speech can be heard in the car, or that the app behaves safely there. Only this test can show those things.

The route is the draft "Warley Hill to Eagle Way" practice route in Brentwood. It is not an official DVSA test route and has not been road-verified.

## People and safety

- **Driver:** a full licence holder. The driver never touches the phone and follows road signs, markings and traffic law whatever the app says. Any test step that would need an unsafe or illegal manoeuvre is abandoned.
- **Passenger (operator):** starts and stops the app, records the screen, and writes down times and what was heard. The passenger never tells the driver to make a sudden manoeuvre.
- **Phone:** in a fixed cradle the passenger can see. Volume high; test on the phone speaker first. Mute other audio, or note what was playing.
- **Abort:** stop the test at any point if traffic, roadworks or a closure makes a step unsafe. Note the time and reason, then end practice once safely parked.

The deliberate missed turn (step 5) is made only where it is legal and safe: a normal turn into a side road that the route does not use. Never stop, reverse or turn in the road to set it up.

## Before setting off (parked safely)

1. **Build.** Open Menu. The footer shows the version and build number. Record it. The test needs a build containing commit `9ad951e` or later (build 10 or later, once uploaded with approval). Build 9 does not have the fixes described in STATUS.md.
2. **Permissions.** iPhone Settings → Driving Test Routes Practice → Location: *While Using the App* (or Always) with **Precise Location on**.
3. **Settings.** Menu → Navigation settings: *Spoken directions* on. Note the units and map style.
4. **Screen recording.** Control Centre → long-press Screen Recording → Microphone **on**, so the cabin audio (the app's speech) is captured. Start recording.
5. **Start position.** Park legally 1–2 km from the Warley Hill start (the start is the point shown on the route preview, on Warley Hill heading south). Write down where.
6. Low Power Mode off; phone charging if possible.

## Procedure

Write down the clock time of every observation. The screen recording is the primary evidence; the notes help find moments in it.

| Step | Action | Expected | Record |
| --- | --- | --- | --- |
| 1 | Test Centres → Brentwood → Warley Hill to Eagle Way → Navigate. Confirm parked safely. | Map and route preview; "Driving to the start · not part of practice". Spoken first direction. | Time; first words heard |
| 2 | Drive the approach as directed. | Turn-by-turn speech you can hear clearly; banner matches the road. Nothing is counted as practice. | Any wrong, late or missing direction |
| 3 | Reach the Warley Hill start heading south. | "You have reached the start. The practice route begins now." Status changes to "Following the original practice route", then "Original route · section 2 of 8" at the first checkpoint. | Time; distance past the start when heard |
| 4 | Follow the route down Warley Hill. | No "You will arrive at … checkpoint" speech. No missed-turn message while on the route. | Any false "missed a turn" |
| 5 | **Deliberate missed turn:** where Woodman Road leaves Warley Hill on the left, turn left into Woodman Road (only if safe and legal). Keep driving normally. Do not stop. | Within about 5–10 s of the turn (the simulator confirmed it about 60 m into Woodman Road): "You've missed a turn. Finding a way back to your practice route." Orange "Missed turn" label. | Time of turn; time message started; whether it was heard in full |
| 6 | Follow the reconnection directions. | Directions start after the missed-turn message, without cutting it off. Legal route, no U-turn. Mapbox's choice varies between requests. On 4 December one simulator run was offered only a loop (left into Hampden Crescent, round it, right back along Woodman Road, left onto Warley Hill, about 290 m retraced); the next run was offered the forward route Woodman Road → Queen Street → Albert Street → Warley Hill (0 m retraced). The app now ranks the forward route first whenever Mapbox offers it. | Roads used; any loop back along Woodman Road; any instruction that was confusing or late |
| 7 | Rejoin Warley Hill heading south. | "You're back on your practice route." heard once, in full, as you rejoin. There should be no "You have arrived at your practice route" beforehand. Status shows "Original route · section … · 1 reconnections". | Time; heard in full? |
| 8 | Follow the rest of the route to Eagle Way. | Directions continue for the remaining sections. No further missed-turn messages. | Any problem |
| 9 | Reach the finish on Eagle Way. | "Practice route complete. Stop only where it is safe and legal." Status: route finished with 1 skipped range. | Time |
| 10 | Park safely. Tap **View test report**, then Menu → Pilot testing (Test modes and diagnostics) → **Share test event report**. Stop the screen recording. | Report shared as a .json file. | Send the report, the recording and the notes |

### Optional second run: miss a real turn

Repeat from step 3. Then miss a turn the route actually makes: where the route turns from Warley Hill into Eagle Way, continue straight on if that is legal and safe. Expect the same missed-turn message, a connector to Eagle Way ahead, and the back-on-route message. If the app says no suitable connection was found, record it. It should never send the car back to an earlier part of the route.

## Pass criteria

The test passes only if all of these hold. Anything else is recorded as a failure, with its time.

1. The approach led to the start, and practice began there by itself with the start message.
2. Directions were spoken, audible and timely on the practice route. No checkpoint arrival sentences were spoken.
3. No missed-turn message while the car was on the route.
4. After the deliberate wrong turn, "You've missed a turn" and "Finding a way back to your practice route" were heard in full while the car was still moving on Woodman Road.
5. The connector was legal, had no U-turn, and rejoined the original route ahead in its direction of travel. Record whether it looped back along Woodman Road. A loop is not an automatic fail, but it is reported as a learner-experience problem.
6. "You're back on your practice route" was heard in full on rejoining.
7. The remaining sections were guided to Eagle Way and completion was announced.
8. The shared report's `appBuild` matches the build in step 1.

## Reading the report

The report never contains GPS positions or the Mapbox token.

- `appBuild`: the installed build.
- `events`: seconds from the start of guidance to `approach_started`, `start_reached`, `deviation_confirmed`, `connector_accepted_to_N`, `rejoined_original`, `finished`, and any `gps_unreliable` / `gps_recovered`.
- `speech`: every message the app tried to say, when, whether it was a priority message, and its outcome. `spoken` means the speech engine finished it. `cancelled` means it was cut off. Neither proves it was audible in the car; the recording shows that.
- `connectorCandidates`: for each recovery attempt, the connectors Mapbox offered to each checkpoint ahead, with their roads, length, `retracedMetres` (driving back along road already used), `score` (lower is better) and `outcome` (`chosen`, `ranked_lower`, `rejected`, `rejected_u_turn`, `request_failed`).

A failed step should be matched with the report's events and speech around the same time, before any fix is proposed.

## What this test does not establish

- One drive on one route at one time of day. Mapbox connector choice varies between requests, and GPS quality varies with conditions.
- It does not road-verify the route itself: restrictions, closures, start and finish stopping places still need a separate review.
- Lock screen, Bluetooth/CarPlay audio, phone calls and long background periods are separate cases in [IPHONE_TEST.md](IPHONE_TEST.md).
