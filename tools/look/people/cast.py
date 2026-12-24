"""Who lives in the valley: age, build and face of each person, for mh.Body."""

D = {}

D["shepherd"] = dict(tall=1.72, male=1, age=33, muscle=.62, weight=.44, height=.52, ideal=.6, race={"caucasian": .62, "african": .38},
    details={"nose/nose-hump-incr": .55, "nose/nose-scale-depth-incr": .3, "nose/nose-width1-incr": .2, "head/head-rectangular": .35,
             "chin/chin-width-incr": .3, "chin/chin-prominent-incr": .2, "cheek/lr-cheek-bones-incr": .5, "mouth/mouth-lowerlip-volume-incr": .3,
             "eyes/lr-eye-eyefold-down": .3, "eyebrows/eyebrows-trans-down": .35, "neck/neck-scale-horiz-incr": .3, "asym/asym-nose-1-l": .4,
             "asym/asym-jaw-1-r": .3, "asym/asym-brown-1-l": .4, "expression/units/caucasian/mouth-corner-puller": .10, "ears/lr-ear-wing-incr": .3})

D["elder"] = dict(tall=1.52, male=0, age=74, muscle=.35, weight=.42, height=.32, ideal=.35, race={"caucasian": .75, "african": .25},
    details={"nose/nose-hump-incr": .4, "nose/nose-point-down": .5, "nose/nose-scale-vert-incr": .3, "cheek/lr-cheek-volume-decr": .6, "cheek/lr-cheek-bones-incr": .7,
             "mouth/mouth-lowerlip-volume-decr": .6, "mouth/mouth-upperlip-volume-decr": .6, "head/head-age-incr": .6, "head/head-oval": .3, "eyes/lr-eye-bag-incr": .5,
             "eyes/lr-eye-corner2-down": .4, "neck/neck-double-incr": .15, "asym/asym-mouth-1-l": .5, "asym/asym-eye-3-r": .4,
             "expression/units/caucasian/mouth-corner-puller": .22, "expression/units/caucasian/eye-lr-slit": .18})

D["grinder"] = dict(tall=1.6, male=0, age=36, muscle=.55, weight=.55, height=.45, ideal=.45, race={"caucasian": .7, "african": .3},
    details={"nose/nose-scale-depth-incr": .25, "nose/nose-width2-incr": .3, "cheek/lr-cheek-volume-incr": .3, "head/head-round": .3, "mouth/mouth-lowerlip-volume-incr": .3,
             "eyes/lr-eye-height2-incr": .25, "eyebrows/eyebrows-trans-down": .15, "chin/chin-width-incr": .15, "asym/asym-nose-2-r": .3, "asym/asym-eye-1-l": .3})

D["watcher"] = dict(tall=1.76, male=1, age=47, muscle=.55, weight=.34, height=.62, ideal=.55, race={"caucasian": .5, "african": .5},
    details={"nose/nose-hump-incr": .35, "nose/nose-scale-vert-incr": .3, "head/head-scale-vert-incr": .2, "head/head-oval": .5, "cheek/lr-cheek-volume-decr": .6,
             "cheek/lr-cheek-bones-incr": .6, "eyes/lr-eye-eyefold-angle-down": .3, "eyebrows/eyebrows-trans-down": .5, "chin/chin-height-incr": .2,
             "mouth/mouth-scale-horiz-incr": .25, "asym/asym-brown-2-r": .5, "asym/asym-nose-3-l": .3, "expression/units/caucasian/eye-lr-slit": .22, "forehead/forehead-trans-backward": .3})

D["jar_woman"] = dict(tall=1.63, male=0, age=24, muscle=.5, weight=.45, height=.55, ideal=.7, race={"caucasian": .55, "african": .45},
    details={"nose/nose-point-up": .1, "nose/nose-width2-incr": .15, "cheek/lr-cheek-bones-incr": .4, "head/head-diamond": .2, "mouth/mouth-upperlip-volume-incr": .3,
             "mouth/mouth-lowerlip-volume-incr": .35, "eyes/lr-eye-scale-incr": .15, "chin/chin-triangle": .2, "asym/asym-mouth-2-r": .3, "asym/asym-eye-2-l": .3})

D["mender"] = dict(tall=1.66, male=1, age=62, muscle=.45, weight=.56, height=.42, ideal=.4, race={"caucasian": .8, "african": .2},
    details={"nose/nose-volume-incr": .3, "nose/nose-hump-incr": .3, "nose/nose-scale-horiz-incr": .3, "head/head-square": .3, "eyes/lr-eye-bag-incr": .6, "cheek/lr-cheek-volume-incr": .1,
             "eyebrows/eyebrows-trans-forward": .4, "mouth/mouth-angles-down": .2, "ears/lr-ear-scale-incr": .4, "neck/neck-double-incr": .3,
             "asym/asym-nose-4-r": .5, "asym/asym-jaw-2-l": .4, "expression/units/caucasian/eyebrows-lr-down": .2})

D["child"] = dict(tall=1.31, male=.6, age=9.6, muscle=.5, weight=.46, height=.5, ideal=.5, race={"caucasian": .6, "african": .4},
    details={"nose/nose-width2-incr": .1, "ears/lr-ear-wing-incr": .5, "eyes/lr-eye-scale-incr": .1, "asym/asym-mouth-1-r": .3, "expression/units/caucasian/mouth-corner-puller": .15})

D["wanderer"] = dict(tall=1.72, male=1, age=30, muscle=.60, weight=.42, height=.5, ideal=.6, race={"caucasian": .6, "african": .4}, details={})
