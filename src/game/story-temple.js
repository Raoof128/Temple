// Chapter two: the last days before the dedication of the Temple (2 Chronicles 5). Same step format as chapter one.
// Solomon only ever quotes real proverbs. The few words around them are ours and are kept very short.

const H = 'ppl.huram', T = 'ppl.trumpeter', S = 'ppl.solomon', K = 'ppl.lamps';

export default {
  id: 'temple', title: 'Before the feast', date: '1KI 8:2',
  blurb: 'Nearly five hundred years after the tent. You are somebody else, and you are new here too.',
  ranks: ['Also new', 'Friend of the oxen', 'Knows left from right', 'Allowed on the gold', 'Carrier of short sentences', 'Good with nervous people', 'Part of one'],

  scenes: [
    {
      id: 'oxen', who: H, title: 'Twelve oxen', task: 'Set the oxen round the sea',
      before: [
        { quote: '1KI 6:38' },
        { by: H, say: 'Stop! There. Stay there. From there you get all of it at once.' },
        { by: H, say: 'Ten cubits across, five deep, cast in clay down in the plain of the Jordan. I had eyebrows when we started.' },
        { you: [
          { say: 'It’s a very large basin.', back: true, then: [{ by: H, say: 'It is a sea.' }, { by: H, say: 'Friend, I was there. It’s a sea.' }] },
          { say: 'How did you get it up here?', back: true, then: [{ by: H, say: 'I’m so glad that you asked.' }, { by: H, say: 'Carefully.' }] },
          { say: 'Did the eyebrows hurt?', back: true, then: [{ by: H, say: 'They were gone before they could tell me.' }] },
          { say: 'What do you need?', then: [{ by: H, say: 'Two hands and no opinions.' }] },
        ] },
        { by: H, say: 'Twelve oxen carry it, and I know every one by name. That’s Patience. That’s Other Patience.' },
        { by: H, say: 'These are the little clay ones, from when I was working it out. Set them round the way the big ones stand.' },
      ],
      job: {
        kind: 'ring', prompt: 'Stand the twelve oxen round the sea, the way the verse has them.', ref: '1KI 7:25',
        names: ['Patience', 'Other Patience', 'Thunder', 'Thunder’s Mother', 'Handsome', 'Nearly Handsome', 'Stubborn', 'Also Stubborn', 'The Quiet One', 'Little Tyre', 'Supper', 'The Last One'],
        inward: 'They’re all looking at each other. Very friendly. Nobody is holding up the sea.',
        many: '{n} on the {side}. Three is a team. {n} is a quarrel with horns.', few: 'Only {n} on the {side}. It’ll lean, and two thousand baths will go and visit the king.', none: 'Nobody on the {side} at all. I see. So the sea is on that side, holding up the air.',
        hints: ['How many sides has a court? North, west, south, east. Twelve oxen. I’ll wait.', 'Three to a side. And think about which end of an ox you’d want to meet on your way to wash.', 'Three north, three west, three south, three east, all looking out. You had it. Your hands were just shy.'],
      },
      after: [
        { by: H, say: 'Three, three, three, three, and every backside in the middle, where nobody has to meet it.' },
        { quote: '1KI 7:25' },
        { you: [
          { say: 'How much does it hold?', back: true, then: [
            { quote: '1KI 7:26', part: 'It held two thousand baths.' }, { quote: '2CH 4:5', part: 'It received and held three thousand baths.' },
            { by: H, say: 'I’ve heard both. I would never argue with the bigger number.' }] },
          { say: 'Ten across and thirty round?', back: true, then: [{ by: H, say: 'Ten at the lip, thirty round the belly. Somebody always turns up with string.' }] },
          { say: 'What’s next?', then: [{ by: H, say: 'More of my work. We’re not going to run out.' }] },
        ] },
      ],
      skip: [{ by: H, say: 'I’ll do it. I like to say goodnight to them anyway.' }],
      fact: { basis: 'stated', refs: ['1KI 7:23-26', '2CH 4:5'], text: 'Three oxen faced each way with their hindquarters inward. Kings has the sea hold 2,000 baths and Chronicles 3,000, and there are several explanations. The oxen have no names in either.' },
    },
    {
      id: 'pillars', who: H, title: 'Whose right hand', task: 'Find Huram’s bronze',
      before: [
        { by: H, say: 'Seven years, and not one hammer heard in that house. Every stone came up from the quarry already right.' },
        { quote: '1KI 6:7' },
        { by: H, say: 'I’m a bronze man. I had to go all the way to the Jordan to hit something.' },
        { by: H, say: 'Now, the two pillars. Jachin is the right one and Boaz is the left. You wouldn’t believe the trouble that one word has caused.' },
        { you: [
          { say: 'Which word?', then: [{ by: H, say: 'Right.' }] },
          { say: 'Boaz?', then: [{ by: H, say: 'No, he’s no trouble. It’s “right”.' }] },
        ] },
      ],
      job: {
        kind: 'find', prompt: 'Find what Huram asks for. Choose it in the picture, or use the list.', at: 's-steps',
        targets: [
          { id: 'tmp.jachin', at: 's-steps', ask: 'Show me Jachin. The right-hand pillar.', found: 'Jachin, on the south side. It’s the house’s right hand, you see, not yours. Turn your back to the door, look east, and there he is.' },
          { id: 'tmp.stands', at: 's-stands', ask: 'Now one of my ten carts. Wheels, lions, basin on top.', found: 'Lions and oxen and cherubim, on a cart for carrying water. Nobody told me to stop, so I didn’t.' },
          { id: 'tmp.vessels', at: 's-gate', ask: 'And the pots, over by the altar. The ones that nobody weighed.', found: 'There was a clerk. He came with a scale and a plan. Then he saw how many pots there were.', more: [
            { quote: '1KI 7:47' },
            { you: [
              { say: 'What happened to the clerk?', then: [{ by: H, say: 'He sat down for a while. He said that he came from a long line of careful men.' }] },
              { say: 'I’d have weighed them.', then: [{ by: H, say: 'So he said. He was a thin man. He had a pen behind his ear.' }] },
            ] }] },
        ],
        wrong: {
          'tmp.boaz': 'That’s Boaz. It happens to him every day. He has stopped turning round.', 'tmp.sea': 'That’s the sea. I’m flattered. Look again.', 'tmp.altar': 'That’s the altar. Also mine. Also not it.',
          'tmp.platform': 'That’s the king’s platform. Five cubits by five. He asked for plain. It hurt me.', 'tmp.podium': 'Those are the steps. Stone. I had nothing to do with them, as you can see.',
          'tmp.priest': 'That’s the high priest. Lower your hand.', 'tmp.walls': 'That’s the house. You’ve found the house. Well done.', 'tmp.court': 'That’s the court. You’re standing in it.', 'tmp.ramp': 'That’s the ramp. It goes up.',
          'ppl.huram': 'That’s me. I would have chosen me as well.', 'ppl.solomon': 'That’s the king. Don’t point.', 'ppl.trumpeter': 'That’s a boy with a trumpet. Give him some air.',
        },
        wrongAny: 'That’s {name}. Lovely. Not what I asked for.', nothing: 'That’s the sky. I didn’t make the sky.',
        list: ['tmp.boaz', 'tmp.stands', 'tmp.platform', 'tmp.jachin', 'tmp.altar', 'tmp.vessels'],
        hints: ['You are facing the house. The house is facing you. Whose right hand would the house mean?', 'Jachin stands to the south, and south is on your left as you look at the door. The carts are along both sides of the house. The pots are by the altar.', 'Use the list, friend. The names are on it. I’d have put them on the bronze, but the king said no.'],
      },
      after: [
        { quote: '1KI 7:21' },
        { by: H, say: 'Go inside, there’s an old man who wants a word with you about wicks.' },
        { by: H, say: 'It’ll be more than one.' },
      ],
      skip: [{ by: H, say: 'You’re tired. It’s a lot of bronze. Sit in the shade of something I made.' }],
      fact: { basis: 'inferred', refs: ['1KI 7:21', '1KI 7:47'], text: 'Right and left are taken as for a person facing east, so Jachin is on the south. Others read them the opposite way. The vessels were never weighed. The clerk is ours.' },
    },
    {
      id: 'wicks', who: K, title: 'Opinions about wicks', task: 'Set seven wicks to please the keeper',
      before: [
        { by: K, say: 'Wipe your feet. That’s gold.' },
        { quote: '1KI 6:30' },
        { you: [
          { say: 'The floor is gold?', then: [{ by: K, say: 'Floor, walls, doors. If I drop a wick, I can see it from eight sides.' }] },
          { say: 'Where should I stand?', then: [{ by: K, say: 'On the gold. There’s no other kind in here. Just try to look sorry about it.' }] },
        ] },
        { by: K, say: 'Ten stands, seven lamps on each. Seventy wicks, every evening. I’ve been told that I hum.' },
        { you: [
          { say: 'You’re humming now.', then: [{ by: K, say: 'That’s the lamps.' }] },
          { say: 'What’s the tune?', then: [{ by: K, say: 'What tune?' }] },
        ] },
        { by: K, say: 'Do this stand for me. Seven wicks, all different lengths. Nobody wrote down how to do it, so I’ve had to have opinions.' },
      ],
      job: {
        kind: 'wicks', prompt: 'Swap the wicks until the keeper has nothing left to say.', start: [4, 5, 2, 3, 6, 7, 1], ref: '2CH 13:11',
        opinions: [
          { rule: 'middle', say: 'The longest goes in the middle. It has earned it.' },
          { rule: 'ends', say: 'The shortest at the left end, the next shortest at the right end. I know why. You don’t need to.' },
          { rule: 'draught', say: 'The second longest goes left of the middle. There’s a draught on the right.' },
          { rule: 'neighbours', say: 'Never put two side by side when one is only a finger longer. They compare.' },
        ],
        hints: ['Do the ones I was clear about first. The middle, then the two ends.', 'Now the second longest. It can’t go beside the longest, can it? They’d compare. So where does that leave?', 'From the left: 1, 6, 4, 7, 3, 5, 2. Don’t tell the others that I told you. The lamps, I mean.'],
      },
      after: [
        { note: 'He looks at it for some time. He hums.' },
        { by: K, say: 'That’ll do until morning.' },
        { quote: '2CH 13:11', part: 'care for the gold lamp stand with its lamps, to burn every evening' },
        { by: K, say: 'They’re bringing the old tent up with the ark, you know. My wife’s people used to carry part of it. The silver sockets.' },
        { by: K, say: 'They had a name for every one of those. A hundred names, and not a kind word in the lot.' },
        { by: K, say: 'The king wants to see you. Don’t worry. Whatever he says, it’ll be short.' },
      ],
      skip: [{ by: K, say: 'Leave it to me. I was only going to do it again after you’d gone.' }],
      fact: { basis: 'inferred', refs: ['1KI 7:49', '2CH 4:7', '1KI 8:4'], text: 'Ten gold lampstands stood in the hall, five on each side. Seven lamps on each follows the lampstand of Exodus. The text says nothing about wicks. The old tent did come up with the ark.' },
    },
    {
      id: 'proverbs', who: S, title: 'Short answers', task: 'Carry the king’s answers',
      before: [
        { note: 'Everything the king quotes is a real proverb, shown with its reference. His other lines are ours, so we have kept them short.' },
        { by: S, say: 'You have a question.' },
        { you: [
          { say: 'Are you really the wisest man alive?', back: true, then: [{ by: S, quote: 'PRO 27:2' }] },
          { say: 'It’s my first day. Any advice?', back: true, then: [{ by: S, quote: 'PRO 17:28' }] },
          { say: 'Somebody has left honey cake at the gate.', back: true, then: [{ by: S, quote: 'PRO 25:16' }] },
          { say: 'How do you build a house like this?', back: true, then: [{ by: S, quote: 'PRO 24:3' }, { by: S, say: 'And cedar.' }] },
          { say: 'Say nothing.', quiet: true, then: [{ by: S, say: 'Good.' }] },
        ] },
        { by: S, say: 'Four people want an answer before the feast.' },
        { you: [
          { say: 'Why not tell them yourself?', then: [{ by: S, quote: 'PRO 15:23' }] },
          { say: 'Which answer goes to which?', then: [{ by: S, say: 'That is the work.' }] },
        ] },
      ],
      job: {
        kind: 'match', prompt: 'Choose the proverb that answers.',
        troubles: [
          { id: 'trumpet', from: 'The porters at the east gate', text: 'A young priest practises his trumpet under their window, before sunrise. He says that it’s to cheer them up.', answer: 'PRO 27:14', right: 'The porters ask if they may have it carved over his door.' },
          { id: 'copper', from: 'Huram of Tyre', text: 'A merchant looked over his spare copper, called it rubbish, bought it for very little, and has been singing ever since.', answer: 'PRO 20:14', right: 'Huram laughs until he has to sit down. Then he asks where the merchant lives.' },
          { id: 'visitor', from: 'The keeper of the lamps', text: 'His neighbour dropped in on the first day of the week, to see the lamps. He’s still there.', answer: 'PRO 25:17', right: 'The neighbour reads it twice, agrees with every word, and asks what’s for supper.' },
          { id: 'nephew', from: 'A stonecutter', text: 'His nephew has built himself a fine house and planted nothing. He would like to eat with his uncle until harvest.', answer: 'PRO 24:27', right: 'The nephew has gone out to look at a field. He says that it was large.' },
        ],
        cards: ['PRO 25:17', 'PRO 17:12', 'PRO 24:27', 'PRO 27:14', 'PRO 20:14'],
        spare: { 'PRO 17:12': 'Keep that one. You will want it later.' },
        wrong: ['No.', 'Read it to the end.', 'Slowly.'],
        hints: ['Read the last line first.', 'A trumpet is a loud voice. A foot can be in a house too often. “It’s no good” is what a buyer says.', 'It is this one: {answer}.'],
      },
      after: [
        { by: S, say: 'One more. It is not for you.' },
        { by: S, quote: 'PRO 12:25' },
        { by: S, say: 'The boy with the trumpet.' },
      ],
      skip: [{ by: S, say: 'Another day.' }],
      fact: { basis: 'stated', refs: ['PRO 27:14', 'PRO 20:14', 'PRO 25:17', 'PRO 24:27'], text: 'The proverbs are quoted in full from the World English Bible. The four people with troubles are invented, though the neighbour feels familiar.' },
    },
    {
      id: 'dull', who: T, title: 'Something dull', task: 'Take the trumpeter’s mind off it',
      before: [
        { by: T, say: 'Don’t talk to me. No, do. Talk to me. Talk about something dull.' },
        { you: [
          { say: 'The king sent you this.', then: [{ quote: 'PRO 12:25' }, { by: T, say: 'That’s kind. Did he say anything about breathing?' }] },
          { say: 'What’s the matter?', then: [{ by: T, say: 'Nothing. A hundred and twenty trumpets, and everyone in Israel listening, and me.' }] },
        ] },
        { quote: '2CH 5:12', part: 'with them one hundred twenty priests sounding with trumpets' },
        { by: T, say: 'We’re to sound as one. So if I come in early, that’s two.' },
        { you: [
          { say: 'And if you come in late?', then: [{ by: T, say: 'That’s also two.' }, { by: T, say: 'I hadn’t thought of late.' }] },
          { say: 'I’m sure it’ll be fine.', then: [{ by: T, say: 'That’s what people say when it’s somebody else’s trumpet.' }] },
        ] },
        { by: T, say: 'Tell me how high things are. I’ll listen. It’ll be soothing.' },
      ],
      job: {
        kind: 'guess', prompt: 'How many cubits?', max: 30, at: 's-steps',
        rounds: [
          { of: 'tmp.platform', dim: 'Height', ask: 'The king’s platform, there, the bronze one. How high?', at: 's-steps', rod: [[11, 0, 40.6], [11, 1, 40.6]] },
          { of: 'tmp.jachin', dim: 'Shaft height', ask: 'That pillar. Only the shaft, not the lilies. How high?', at: 's-steps', rod: [[-2.8, 3, 21.4], [-2.8, 4, 21.4]] },
          { of: 'tmp.altar', dim: 'Height', ask: 'The altar behind us. How high?', at: 's-gate', rod: [[10.6, 0, 72.6], [10.6, 1, 72.6]] },
        ],
        exact: ['Yes. How did you do that? Can you do it with time?', 'Exactly. All right, now I’m nervous for you.'],
        near: ['Out by {n}. That’s close. Close is what worries me.', 'Out by {n}. Nobody would notice. That’s what I keep telling myself.'],
        off: ['Out by {n}. I feel a bit better, thank you.', 'Out by {n}. And you’re still standing here, breathing. I see.'],
        far: ['Out by {n}. Oh, that’s wonderful. I’m not the worst one here.', 'Out by {n}. Could you say that again? Slowly?'],
        saysSo: 'It does say. It’s written down. Have a go, please, I was enjoying this.',
        hints: ['There’s a rod by it, one cubit long. I’ve been staring at it all morning.', 'I’m about four cubits, if I stand up. I’m not going to stand up.', 'It’s {answer}. Say it as if you knew.'],
      },
      after: [
        { quote: '2CH 6:13', part: 'Solomon had made a bronze platform, five cubits long, five cubits wide, and three cubits high' },
        { by: T, say: 'I can feel my hands again.' },
        { by: T, say: 'Would you do one more thing for me? It’s only nodding.' },
      ],
      skip: [{ by: T, say: 'That’s all right. I’ll count the paving. I’ve done it twice. It’s different every time.' }],
      fact: { basis: 'stated', refs: ['1KI 7:15', '2CH 6:13', '2CH 4:1', '2CH 3:15'], text: 'All three heights are in the text. Chronicles also gives the pillars 35 cubits, and readers have several ways to explain it. We follow Kings.' },
    },
    {
      id: 'one', who: T, title: 'As one', task: 'Give the trumpeter the sign',
      before: [
        { by: T, say: 'They breathe in, they lift, and when every trumpet is level, they sound. Watch them and nod to me on the sound.' },
        { by: T, say: 'Not before. Not after. I know that you know. I’m saying it for me.' },
      ],
      job: {
        kind: 'sign', prompt: 'Nod when every trumpet is level.', ref: '2CH 5:13',
        rounds: [
          ['They stand up straight.', 'They breathe in.', 'They lift the trumpets.', 'Every trumpet is level.'],
          ['They breathe in.', 'Somebody’s sandal squeaks.', 'They all breathe out and look at the sandal.', 'They breathe in again.', 'They lift the trumpets.', 'Every trumpet is level.'],
          ['They breathe in.', 'They lift the trumpets.', 'An ox walks past. Nobody looks at it. Everybody wants to.', 'Every trumpet is level.'],
        ],
        early: ['Early. That was two. I told you about two.', 'Early. Somebody’s uncle turned round.'],
        late: ['Late. A hundred and nineteen people are being very kind about it.', 'Late. I was level for ages.'],
        good: ['One. That was one.', 'One. I didn’t even hear the sandal.', 'One.'],
        hints: ['Don’t watch me, I’m no use. Watch their trumpets.', 'Breathe, lift, level. It’s the level one you want.', 'When it says that every trumpet is level, nod. I’d do the same for you.'],
      },
      after: [
        { you: [
          { say: 'You didn’t come in early once.', then: [{ by: T, say: 'I know. I forgot to worry. Don’t mention it, it’ll come back.' }] },
          { say: 'That sounded like one to me.', then: [{ by: T, say: 'It did, didn’t it? I couldn’t hear myself at all. It was lovely.' }] },
        ] },
        { by: T, say: 'They’re coming up with the ark. Find somewhere to stand.' },
      ],
      skip: [{ by: T, say: 'Never mind. I’ll shut my eyes and go when I feel the draught.' }],
      fact: { basis: 'stated', refs: ['2CH 5:12-13'], text: 'The 120 priests with trumpets are in the text, and so is “as one”. The sandal is not.' },
    },
  ],

  ending: [
    { go: 's-steps' },
    { hush: true },
    { note: 'The ark is in its place, and the priests have come out.' },
    { quote: '2CH 5:13', part: 'when the trumpeters and singers were as one, to make one sound to be heard in praising and thanking the LORD' },
    { cloud: 1 },
    { quote: '1KI 8:10' },
    { quote: '1KI 8:11' },
  ],

  chat: {
    [H]: ['Go and say good morning to Supper. He gets left out.', 'Two thousand baths, and nobody has thanked me for one.', 'In Tyre they’d have let me sign it. Small. On every ox.'],
    [T]: ['Is it time? It’s not time. I knew that.', 'I practise by the east gate, before sunrise. I think it cheers them up.', 'Do I look level to you?'],
    [S]: [{ quote: 'PRO 17:22' }, { quote: 'PRO 16:24' }, { quote: 'PRO 27:1' }],
    [K]: ['Flax. Never wool. I’ve said all I’m going to say about wool.', 'One of them’s smoking. Don’t help me. I’ll know which.', 'That neighbour of mine was in again. He never once looked at the lamps.'],
  },
};
