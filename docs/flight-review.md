# Greenskeeper flight review

The strongest moment is the sliver of light at the edge of the spinning ball. It lasts only a few frames. A visitor can pause there, roll the scroll wheel back and reveal it a second time. That interaction is the reason to keep this shot on the homepage.

## Independent visual review

These are subjective scores from separate passes on the film frames. The reviewer did not score browser performance or the HTML interface.

| Pass | Score | What the reviewer saw |
| --- | --- | --- |
| Original edit | 4/10 overall | A strong 8/10 opening still gave way to a visibly steered drive. |
| Original handoff | 2/10 | The tree, sky, ocean and overhead course overlapped. Stopping halfway exposed two horizons and a tracer over the wrong scene. |
| Revised flight | 9/10 direction, 8/10 continuity | The coastal reveal reads as one forward move. The ball stays on axis as the horizon leaves the top of the frame. |
| Revised light | 6/10 on the first pass, 8.5/10 after correction | The first flare shone through an opaque ball. The corrected light starts at the exposed rim, with the ball in shadow. |
| Late review before the final putt revision | 7.5/10 overall, 5/10 finish | The ball was visibly wider than the cup. The tracer survived the drop. The green looked too yellow under the late sun. |

## What changed

- **Flight direction.** In the earlier portrait crop the ball center moved from 271 to 125 and back to 204 pixels on a 390-pixel display. The new crop compensates for the macro lens shift. At launch the ball is centered and the sun is already just to its right.
- **Camera.** The original edit moved the painted horizon sideways. The new tracking camera starts about 24 cm behind the ball and rises over the course while pitching down. The two close lenses are matched against one ball silhouette. The aerial view comes from the same moving camera that follows the ball through the sun.
- **Light.** Samples 94–99 are the critical moment. The solar disc appears as the ball clears it. The rim and glare react to the exposed area. The course sharpens below the horizon before the tracer appears.
- **Approach.** The camera now samples across the start of the next shot. Across samples 223–224 the mean absolute change in grayscale fell from 18.81 to 10.35 on a 0–255 scale. The neighboring changes now progress through 6.35, 9.00, 10.35 and 12.75. The second approach received the same correction.
- **Putting.** The final revision reduces the ball to near physical size, increases cup visibility, cools the light, ends the tracer before the drop and lowers the ball through the surface. The coastal badge grows from the cup and its gold stitches follow the scroll position.
- **App.** One phone remains in place while Memories, Badge Studio and Stats change inside it. The app waits until the aerial scene is established. The end badge and the phone reverse with the footage.

## What still limits realism

The distant ball and tracer remain deliberately enlarged. A regulation ball at full aerial scale would be less than a pixel wide. The course is a stylized render and its grass texture loses detail in portrait crops. The phone shows real app screens with different courses. The most distinctive future improvement would be a single saved round that carries the exact coastline from the flight into the photo, the embroidered badge and the scorecard. That would require matching app captures.

## How to judge the next iteration

1. Slowly reverse across the sun. Check that the bright spot stays on the exposed side of the ball.
2. Pause anywhere during the climb. Look for a second outline, a ghost tree or a sideways change in heading.
3. Scroll a screen forward, immediately reverse and check that the phone and yardage follow the displayed shot.
4. Stop on the putt and roll back through the badge. The cup should be the origin of the transition in both directions.
5. Test on an actual phone over cellular. Local playback cannot establish cold-cache performance on a slow connection.

## Browser measurements

An instrumented local page scrolled the real homepage to the end over eight seconds and reversed over eight seconds. It measured changes in the timeline transform on browser animation callbacks. This measures UI update intervals, not the physical display refresh rate or the number of unique film samples.

| Desktop test | 95th percentile | Longest interval |
| --- | --- | --- |
| Decoded image sheets, first full pass | 17 ms | 183 ms |
| Decoded image sheets, repeat | 17 ms | 42 ms |
| Direct bitmap decoding, first full pass | 10 ms | 26 ms |
| Direct bitmap decoding, repeat | 10 ms | 150 ms at the last frame |

Both bitmap runs reversed to the exact starting position. The release keeps extra frames behind the playhead at the end for immediate reversal. Open the site over HTTP for direct bitmap decoding. Opening the local HTML file uses the image fallback. The footage is 960 × 540 at 48 fps, with subframe blending during scroll. The full sequence transfers about 15 MB progressively.

After increasing the return buffer at the ends, the final local pass recorded 1,961 timeline updates across 1,994 animation callbacks, a 9 ms 95th percentile and a maximum gap of 25 ms. This is one local run. A slow connection or a device under memory pressure can still stall.
