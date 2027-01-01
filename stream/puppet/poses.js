// The shapes of her hand and the places of her arms. f: index, middle, ring, little - [to the side, bend of the first
// joint, of the second]; t: the thumb - [away from the fingers, to the palm] of its three bones; twist: 0 the palm to
// the viewer, 1.57 its narrow side, 3.14 the back; tilt - the fingers towards the viewer.
const HAND = {
  lie: { f: [.05, .26, .34, .0, .3, .4, -.05, .32, .42, -.12, .34, .4], t: [.35, .35, .1, .4, 0, .5], twist: 1.95, tilt: .12 },
  loose: { f: [.04, .34, .44, -.02, .42, .52, -.08, .48, .56, -.16, .52, .56], t: [.5, .3, .25, .35, .1, .45], twist: 1.7, tilt: .1 },
  open: { f: [.13, .06, .1, 0, .05, .1, -.14, .07, .12, -.36, .1, .14], t: [.67, .08, .45, .12, .49, .1], twist: .12, tilt: 0 },
  offer: { f: [.1, .1, .2, 0, .16, .26, -.12, .22, .3, -.28, .26, .32], t: [.8, .1, .7, .15, .6, .2], twist: .85, tilt: .75 },
  point: { f: [0, .06, .1, 0, 1.2, 1.4, -.03, 1.3, 1.45, -.06, 1.35, 1.45], t: [.55, .35, .1, .5, -.2, .6], twist: .2, tilt: .1 },
  fist: { f: [0, 1.2, 1.4, 0, 1.3, 1.45, -.03, 1.35, 1.5, -.06, 1.4, 1.5], t: [.4, .6, -.2, .8, -.5, .8], twist: 1.9, tilt: 0 },
  pinch: { f: [.02, .78, .8, -.02, .5, .62, -.09, .4, .5, -.2, .34, .42], t: [.42, .62, .3, .72, .22, .74], twist: 1.25, tilt: .1 },
  heart: { f: [.02, .62, 1.0, 0, .68, 1.06, 0, .66, 1.08, 0, .58, 1.05], t: [.5, 1.32, .5, 1.62, .5, 1.62], twist: 1.8, tilt: 0 },
  shy: { f: [0, .682, .08, 0, 1.15, 1.5, -.02, 1.25, 1.5, -.04, 1.3, 1.5], t: [.4, .6, -.2, .8, -.5, .8], twist: 2.35, tilt: 0 },
  near: { f: [.05, .1, .2, 0, .1, .22, -.06, .12, .24, -.14, .14, .26], t: [.42, .35, .2, .35, .1, .4], twist: 1.57, tilt: 0 },
  clasp: { f: [.03, .35, 1.0, 0, .38, 1.05, -.03, .4, 1.05, -.08, .42, 1.0], t: [.35, .45, .05, .5, -.1, .6], twist: 1.57, tilt: 0 },
  chin: { f: [.1, .4, .35, 0, 1.05, 1.25, -.03, 1.15, 1.35, -.06, 1.2, 1.35], t: [.55, .1, .2, .1, .1, .1], twist: 2.6, tilt: 0 },
  prop: { f: [.05, .3, .42, 0, .38, .48, -.05, .44, .54, -.1, .5, .54], t: [.3, .4, .1, .5, 0, .5], twist: 2.2, tilt: 0 },
  shrug: { f: [.1, 0, .1, 0, .06, .14, -.12, .12, .18, -.28, .16, .2], t: [.8, .1, .7, .15, .6, .2], twist: .8, tilt: .6 }
};
const pose = (hand, arm) => ({ hold: 0, z: 0, bend: 0, ...HAND[hand], ...arm });
// At rest the hands are under the lower edge of the picture, on the keys; the forearms go down and to the viewer.
const REST = [pose('lie', { x: 44, y: 1742, a: 2.35, len: .34, tilt: .9, z: 40 }), pose('lie', { x: 44, y: 1746, a: 2.35, len: .34, tilt: .9 })];
// where the arms go in the gestures, the arm at the left; [one, the other] where they differ. The hand goes on from the
// forearm: over 1 of `bend` to the palm it looks out of joint, and the other
// way it is bent only with the palm up. meet: the hands touch
const PLACE = {
  wave: pose('open', { x: -104, y: 1585, a: .05, len: .84 }),
  apart: pose('loose', { x: -40, y: 1640, a: .62, len: .5 }),
  heart: pose('heart', { x: -31, y: 1600, a: .72, len: .68, bend: -.25, meet: 1 }),
  near: pose('near', { x: 60, y: 1756, a: .12, len: .86, bend: 0 }),
  clasp: [pose('clasp', { x: 278, y: 1756, a: .27, len: 1.03, bend: -.18, meet: 1 }), pose('clasp', { x: 278, y: 1756, a: .27, len: 1.03, bend: -.18, z: 20, meet: 1 })],
  // elbows close to her, the backs of the hands to the viewer; the two fingers are one level line
  shyly: pose('loose', { x: 100, y: 1745, a: .1, len: .56, bend: .4 }),
  shy: pose('shy', { x: 151, y: 1745, a: .1, len: .6, bend: .9, meet: 1 }),
  // the elbows at the ribs, the palms are trays
  shrug: pose('shrug', { x: 216, y: 1640, a: -.35, len: .52, bend: -.75 }),
  // the elbow stands on the table, that is the lower edge of the picture
  chin: pose('chin', { x: 200, y: 1760, a: .27, len: 1.11, hold: 1, bend: -.07, on: [470, 770] }),
  prop: pose('prop', { x: 170, y: 1762, a: .232, len: 1.555, hold: 1, bend: 1.58, on: [430, 735] }),
  // in talk: the palm up to the listener, a thought held in the fingers, one finger up, look over there - at the table
  offer: pose('offer', { x: 130, y: 1712, a: -.3, len: .44, bend: -.72 }),
  pinch: pose('pinch', { x: 0, y: 1676, a: .24, len: .6, bend: .05 }),
  one: pose('point', { x: -20, y: 1664, a: .1, len: .6 }),
  there: pose('point', { x: 285, y: 1660, a: -.92, len: .42, bend: -.36, tilt: .45 }),
  fist: pose('fist', { x: 190, y: 1762, a: .23, len: 1.33, hold: 1, bend: .5, on: [480, 800] }),
  folded: (y, x = 66, len = .98) => [pose('lie', { x, y, a: 1.47, len, bend: -.06, z: 60 }), pose('lie', { x, y: y + 6, a: 1.27, len, bend: .16 })]
};
