// Chapter one: the day the tabernacle was first set up (Exodus 40:17). Story as data. The engine reads it, the
// interface draws it, and tests/game.test.js checks every reference and every quoted word against the scripture file.
//
// Steps:  { by, say }            a character speaks (invented words)
//         { by?, quote, part? }  World English Bible text. `part` must be an exact piece of the verse
//         { note }               the narrator, in plain words
//         { you: [{ say, then, back }] }  what the player can say. back: the choice comes round again
//         { go } a standing point   { cloud } 0 to 1   { hush } people and sound go quiet

const P = 'ppl.porter', I = 'ppl.ithamar', M = 'ppl.mirror', O = 'ppl.oholiab', B = 'ppl.bezalel';

export default {
  id: 'tabernacle', title: 'The first day', date: 'EXO 40:17',
  blurb: 'The tent went up this morning. You were not here, and people have noticed.',
  ranks: ['Person in the way', 'Holder of the other end', 'Trusted with string', 'Trusted with silver, watched', 'Trusted with silver', 'Asked for an opinion', 'Listened to, once', 'One of the crew'],

  scenes: [
    {
      id: 'order', who: P, title: 'What goes up first', task: 'Learn the order of the tent',
      before: [
        { quote: 'EXO 40:17' },
        { by: P, say: 'You’re the new one. You’re late, which was clever. The heavy part is finished.' },
        { you: [
          { say: 'What did I miss?', back: true, then: [{ by: P, say: 'Forty-eight boards, a hundred sockets and the last good day my back will ever have.' }] },
          { say: 'What is that you’re hugging?', back: true, then: [
            { by: P, say: 'A socket. Solid silver. It holds up a corner of a board. There are a hundred, and they gave them all to my family.' },
            { quote: 'EXO 38:27', part: 'one hundred sockets for the one hundred talents, one talent per socket.' },
            { by: P, say: 'I’ve carried this one since dawn. We’re not close.' }] },
          { say: 'I’m ready to work.', then: [{ by: P, say: 'Everyone says that before they lift something.' }] },
        ] },
        { by: P, say: 'It comes down and goes up again every time we move, so you’d better learn the order.' },
        { by: P, say: 'My grandmother taught us everything with sticks. Here. These are your sticks.' },
      ],
      job: {
        kind: 'order', prompt: 'Put the sticks in the order the tent goes up.', from: 'Still in your hand', to: 'In place',
        ref: 'EXO 40:18-33',
        items: [
          { id: 'sockets', label: 'Silver sockets', ref: 'EXO 40:18' },
          { id: 'boards', label: 'Boards, bars and pillars', ref: 'EXO 40:18' },
          { id: 'tent', label: 'The tent and its coverings', ref: 'EXO 40:19' },
          { id: 'ark', label: 'The ark, then the veil before it', ref: 'EXO 40:21' },
          { id: 'room', label: 'Table, lampstand and golden altar', ref: 'EXO 40:22' },
          { id: 'door', label: 'The screen for the door', ref: 'EXO 40:28' },
          { id: 'altar', label: 'The great altar and the basin', ref: 'EXO 40:29' },
          { id: 'court', label: 'The court and its gate', ref: 'EXO 40:33' },
        ],
        // what the porter says when a stick goes down too early, by the piece that should have come first
        early: {
          boards: { any: 'They stood up. For one breath it was lovely. Then forty-eight boards lay down, and one of them lay down on my cousin.' },
          tent: { any: 'You’ve covered the ground. It’s very fine ground now. What were you going to hang the cloth on?' },
          ark: { any: 'No. That one waits until there’s a room ready for it.' },
          room: { sockets: 'So that’s a gold table, in the sand, in the wind. Ithamar is going to have to lie down.', boards: 'So that’s a gold table, in the sand, in the wind. Ithamar is going to have to lie down.', tent: 'No roof yet. You’ve given a gold lampstand to the weather.', any: 'The inner room first. Otherwise we’re squeezing past the good table, and I don’t squeeze.' },
          door: { room: 'Now the door is shut and the furniture is outside. My uncle did this with a bed. He slept next to it for a month.', any: 'A door. Good. Later we can find it something to be the door of.' },
          altar: { door: 'Hang the door screen first. You’ve got a fire going out here and the room is wide open.', any: 'That’s five cubits of bronze altar, and you’ve put it where we need to walk.' },
          court: { sockets: 'A fence, very nice. Now we get to lift forty-eight boards over it.', boards: 'A fence, very nice. Now we get to lift forty-eight boards over it.', any: 'If you shut the gate now, everything still out here stays out here. That includes me.' },
        },
        right: {
          sockets: 'Sockets. Always sockets. You’ll dream about them.', boards: 'Up they go. Watch your fingers. Watch everyone’s fingers.',
          tent: 'Gershon carry the cloth. You’ll hear them singing. It’s because it’s cloth.', ark: 'Yes.', room: 'Kohath bring those in on their shoulders. Hold the curtain for them and look respectful.',
          door: 'Now it’s a room.', altar: 'That stays outside. You’ll see why when it’s lit.', court: 'And the gate last, or we’re all living in there.',
        },
        hints: [
          'Think about what you’d hate to have forgotten once everything else was up.',
          'From the ground up, then from the inside out. The gate is dead last.',
          'Sockets, boards, tent, ark and veil. Then the furniture, the door, the altar and basin, the fence. Say it with me.',
        ],
      },
      after: [
        { by: P, say: 'That’s it. That’s the order. When they write it down, it’ll say that Moses raised it up.' },
        { quote: 'EXO 40:18' },
        { by: P, say: 'And he did. I had the other end.' },
      ],
      skip: [{ by: P, say: 'Give me the sticks. Stand there and look as if you helped. It’s most of the job anyway.' }],
      fact: { basis: 'stated', refs: ['EXO 40:18-33'], text: 'Exodus gives this order. Sorting it into eight sticks is ours, and so is the grandmother.' },
    },
    {
      id: 'wagons', who: P, title: 'Four wagons, eight oxen', task: 'Load the wagons without breaking one',
      before: [
        { by: P, say: 'Good news. The princes sent wagons. Six wagons and twelve oxen, this very day.' },
        { by: P, say: 'Kohath don’t get any. They have to carry their things on their shoulders.' },
        { quote: 'NUM 7:9' },
        { by: P, say: 'I was sorry for them for nearly a whole breath.' },
        { you: [
          { say: 'How many do we get?', then: [{ by: P, say: 'Four wagons and eight oxen. Gershon get two wagons, for their cloth. They keep asking if we’d like a hand.' }] },
          { say: 'Do the oxen know what’s coming?', then: [{ by: P, say: 'The one on the left does. He’s been looking at me. We get eight like him, and four wagons.' }] },
        ] },
        { by: P, say: 'Share it out. If an axle goes, somebody has to tell Ithamar, and it’s your turn.' },
      ],
      job: {
        kind: 'load', prompt: 'Get everything onto the four wagons. No wagon takes more than 125 talents.', ref: 'NUM 7:8', wagons: 4, limit: 125,
        // Talents of 34 kg. Boards 10 x 1.5 x 1/6 cubits at 44.5 cm in acacia of 750 kg a cubic metre: 165 kg, about 5 talents
        loads: [
          { id: 'boards', label: 'Eight boards', plural: 'Boards, eight at a time', weight: 40, n: 6 },
          { id: 'sockets', label: 'Silver sockets', plural: 'Silver sockets, 25 at a time', weight: 25, n: 4 },
          { id: 'court', label: 'Court pillars', plural: 'The court pillars', weight: 50, n: 1 },
          { id: 'bronze', label: 'Bronze and cords', plural: 'Bronze sockets, pins and cords', weight: 40, n: 1 },
          { id: 'bars', label: 'Bars', plural: 'The bars', weight: 28, n: 1 },
          { id: 'pillars', label: 'Tent pillars', plural: 'The tent pillars', weight: 20, n: 1 },
        ],
        breaks: [
          'That was the axle. The ox would like a word with you.',
          'Another one. I’m going to stand over here, so people know whose it was.',
          'It’s the silver. It never looks heavy. That’s how it gets you.',
          'You know there are only four wagons. I’m not blaming you. I’m counting them.',
        ],
        half: 'Look at that. Half of it is on the oxen now. I feel taller.',
        hints: [
          'Don’t give one wagon all the boards. I did that this morning, in my head, and I still hurt my foot.',
          'Three lots of boards make a wagon. Do that twice and the boards are gone.',
          'Boards on two wagons, three lots each. All the silver on the third, with the tent pillars. Everything else on the last. You were nearly there.',
        ],
      },
      after: [
        { by: P, say: 'They’re rolling. The one on the left is limping, but he was limping yesterday as well, for attention.' },
        { quote: 'NUM 7:8' },
        { by: P, say: 'Under the direction of Ithamar. That’s him by the altar, counting. Go and be counted.' },
      ],
      skip: [{ by: P, say: 'Leave it. I’ll talk to the oxen. We understand each other. It’s not a comfort to either of us.' }],
      fact: { basis: 'inferred', refs: ['NUM 7:8', 'EXO 38:27'], text: 'The wagons and oxen are in the text. The weights are our own arithmetic, from thin boards and a talent of about 34 kg, and the axle limit is invented. Even so it comes to four tonnes a wagon. Boards a full cubit thick would weigh six times as much, which is one reason that people still argue about them.' },
    },
    {
      id: 'tally', who: I, title: 'Ithamar’s tally', task: 'Make the silver add up',
      before: [
        { by: I, say: 'Stand still. One. Good. You have been counted.' },
        { you: [
          { say: 'Only once?', then: [{ by: I, say: 'One. That was the second time. You agree with yourself. Most things do not.' }] },
          { say: 'What are you counting?', then: [{ by: I, say: 'What have you got?' }] },
        ] },
        { by: I, say: 'Silver. Half a shekel a man, from 603,550 men. I weighed it. Please do not shake this hand.' },
        { by: I, say: 'It comes to a hundred talents, and 1,775 shekels over. The talents are the sockets. The porters have checked those with their backs.' },
        { by: I, say: 'The 1,775 went on hooks, capitals and fillets. One potsherd for each. I have six potsherds.' },
        { you: [
          { say: 'That’s three too many.', then: [{ by: I, say: 'I know that it is three too many.' }] },
          { say: 'Are you all right?', then: [{ by: I, say: 'No.' }] },
        ] },
      ],
      job: {
        kind: 'tally', prompt: 'Choose one potsherd for each use, so that they add up to 1,775 shekels.', total: 1775, ref: 'EXO 38:28',
        uses: { hooks: 'Hooks', capitals: 'Capitals', fillets: 'Fillets' },
        sherds: [
          { id: 'h1', use: 'hooks', amount: 612 }, { id: 'c1', use: 'capitals', amount: 751 }, { id: 'f1', use: 'fillets', amount: 392 },
          { id: 'h2', use: 'hooks', amount: 640 }, { id: 'c2', use: 'capitals', amount: 725 }, { id: 'f2', use: 'fillets', amount: 410 },
        ],
        over: ['{n} over. I do not have {n} over. I have never in my life had {n} over.', '{n} over. Somebody has given us silver and not told me. I may be ill.', '{n} over. Put it down slowly.'],
        under: ['{n} short. My father will ask about it. He will ask at supper.', '{n} short. I am going to sit on this step for a moment.', '{n} short. It is all right. I am breathing.'],
        hints: ['One of those hooks figures is mine. The other is from a day when I had not slept.', 'It has to end in a five. Only one of the capitals can do that with a round number on each side of it.', 'Capitals, 725. Now hooks and fillets have to make 1,050. You are doing very well. Do not tell anybody that I said so.'],
      },
      after: [
        { by: I, say: '1,775. Count it again.' },
        { you: [
          { say: '1,775.', then: [{ by: I, say: 'Thank you. You have no idea how rarely people do that when I ask.' }] },
          { say: 'We’ve just counted it.', then: [{ by: I, say: 'Yes. Once.' }] },
        ] },
        { quote: 'EXO 38:28' },
        { by: I, say: 'Hooks for the pillars. Yes. The hooks. There is a hook missing.' },
        { by: I, say: 'It can wait. I am perfectly calm. Go and see the woman at the basin.' },
      ],
      skip: [{ by: I, say: 'I shall count it tonight. I was going to count it tonight in any case.' }],
      fact: { basis: 'stated', refs: ['EXO 38:25-28'], text: 'The half shekel, the number of men and the total are in the text, and they agree: 603,550 halves make 100 talents and 1,775 shekels, at 3,000 shekels to the talent. How the 1,775 was divided is not recorded, so the potsherds are invented.' },
    },
    {
      id: 'cubits', who: M, title: 'By eye', task: 'Guess the size of things',
      before: [
        { by: M, say: 'You’ve dust on your nose. Use the basin, everybody does. I come for my head covering.' },
        { you: [
          { say: 'Is one of those your mirror?', back: true, then: [{ by: M, say: 'It’s in there somewhere. About the third ripple.' }] },
          { say: 'Do you miss it?', back: true, then: [{ by: M, say: 'I visit. It has never looked better. I’ve never looked so wide.' }] },
          { say: 'What happens here?', then: [{ by: M, say: 'I ask you how big things are, and you’re wrong. It passes the time.' }] },
        ] },
        { quote: 'EXO 38:8' },
        { by: M, say: 'A cubit is from the elbow to the fingertips. Whose elbow, they were still discussing when I went to bed.' },
        { by: M, say: 'I’ve put out a rod one cubit long. No walking up to things with it. Stand there and use your eyes.' },
      ],
      job: {
        kind: 'guess', prompt: 'How many cubits?', max: 20, at: 't-laver',
        rounds: [
          { of: 'tab.altar', dim: 'Height', ask: 'The altar, over there with the ramp. How high?', at: 't-altar', rod: [[-3.1, 0, 30.4], [-3.1, 1, 30.4]] },
          { of: 'tab.court', dim: 'Height', ask: 'The linen round the court. How high is that?', at: 't-laver', look: [-24.6, 2.6, 6], rod: [[-24.2, 0, 6.6], [-24.2, 1, 6.6]], exact: 'Five. You’ve been talking to the linen.' },
          { of: 'tab.door', dim: 'Width', ask: 'The door screen of the tent. How wide?', at: 't-laver', rod: [[-5, 0.08, 0.9], [-4, 0.08, 0.9]] },
          { of: 'tab.laver', silent: true, ask: 'And my basin. How high is my basin?', at: 't-laver', rod: [[-3.2, 0, 10.4], [-3.2, 1, 10.4]], ref: 'EXO 30:18',
            guessed: 'And where did you read that? Nobody wrote it down. They gave the size of the altar and the table and the tent, and then they got to our mirrors and said, a basin.',
            unsaid: 'Good. You looked before you answered. They wrote down the altar and the table and the tent, cubit by cubit, and then they got to our mirrors and said, a basin.' },
        ],
        exact: ['Exactly right. Don’t do it again, people will talk.', 'Right. Who’s been helping you?'],
        near: ['Out by {n}. Near enough to start an argument.', 'Out by {n}. I’ve known men buy a camel on less.'],
        off: ['Out by {n}. Were you guessing the size or the weather?', 'Out by {n}. Try it with your eyes open.'],
        far: ['Out by {n}. I’m going to sit down, and then I’m going to tell Oholiab.', 'Out by {n}. Bless you.'],
        saysSo: 'It does say. It says so quite plainly. Have a go.',
        hints: ['Look at the rod. Now lay it end over end in your head, and don’t rush.', 'A grown man is about four cubits. Stand the porter next to it, in your mind. He won’t mind.', 'I’ll be nice. It’s {answer}. You’d have got there.'],
        hintSilent: ['Take your time. It’s a trick, and I’m enjoying it.', 'Did anybody tell you how high it is? Did anybody tell anybody?', 'It doesn’t say. So tell me that it doesn’t say.'],
      },
      after: [
        { quote: 'EXO 30:18' },
        { by: M, say: 'It’s all right. I know how big it is. I know how many mirrors.' },
        { you: [
          { say: 'How many?', then: [{ by: M, say: 'It doesn’t say.' }] },
          { say: 'I won’t ask.', then: [{ by: M, say: 'You’ll go far. Not today. But you’ll go.' }] },
        ] },
      ],
      skip: [{ by: M, say: 'Never mind. Tell people you guessed and that I was impressed. I’ll back you up.' }],
      fact: { basis: 'stated', refs: ['EXO 27:1', 'EXO 27:18', 'EXO 30:18'], text: 'The altar and the court have stated heights. The width of the door screen is worked out from the tent. The basin has no size anywhere, so the one you see is drawn at a height that suits washing.' },
    },
    {
      id: 'layers', who: O, title: 'Four layers', task: 'Tell the four layers apart',
      before: [
        { by: O, say: 'Do not touch anything blue.' },
        { you: [
          { say: 'I wasn’t going to.', then: [{ by: O, say: 'They all say that, with their hands behind their backs.' }] },
          { say: 'Which one is blue?', then: [{ by: O, say: 'Which one is blue.' }, { by: O, say: 'Give me a moment.' }] },
          { say: 'What if I already have?', then: [{ by: O, say: 'Show me your hands. Hm. No. Nobody could be that badly dyed by accident.' }] },
        ] },
        { by: O, say: 'Ten curtains of fine linen. Blue, purple, scarlet, cherubim. The best work I will ever do.' },
        { by: O, say: 'And then they put three coverings on top of it. One of them is goat.' },
        { by: O, say: 'Look at the edges. You can still see all four if you know where to grieve.' },
      ],
      job: {
        kind: 'find', prompt: 'Find each layer. Choose it in the picture, or use the list.', at: 't-side',
        targets: [
          { id: 'tab.goat', ask: 'Start with the goats’ hair. You want the cloth with no ambition.', found: 'That is the one. Eleven curtains of it. It keeps the rain out, as people keep telling me.' },
          { id: 'tab.ram', ask: 'Now the red. Rams’ skins, dyed.', found: 'Rams’ skins, dyed red. I would have given them one more day in the pot, but nobody asked me.' },
          { id: 'tab.tachash', ask: 'Now the outside one. Do not ask me what animal it is.', found: 'Tahash. It is called tahash.', more: [
            { you: [
              { say: 'And what is a tahash?', then: [{ by: O, say: 'The top one.' }] },
              { say: 'I didn’t ask.', then: [{ by: O, say: 'Thank you. The last four people asked.' }] },
            ] }] },
          { id: 'tab.linen', ask: 'And now mine. The linen. They left me an edge at the bottom.', found: 'There. Everybody stand still and look at the edge.' },
        ],
        wrong: {
          'tab.court': 'That is the fence. It is white. I have nothing more to say about it.', 'tab.gate': 'That is the gate, and yes, I did do that, and thank you, but no.',
          'tab.pins': 'You have found a tent peg. Go and tell Ithamar. Make him sit down first.', 'tab.boards': 'That is a board. They covered it in gold and then they covered it in goat.',
          'tab.sockets': 'That is a socket. Put it down, a very large man is fond of it.', 'tab.camp': 'That is somebody’s home.', 'tab.standards': 'That is a flag. Nobody asked me about the flags, and it shows.',
          'tab.door': 'That is the door, and I did do the door. But it is not a covering.', 'tab.bars': 'That is a bar. It is a long stick.', 'tab.laver': 'That is the basin. She will be talking about me over there.',
          'ppl.oholiab': 'That is me.',
          'tab.goat': 'That is the goat. We have all met the goat.', 'tab.ram': 'That is the red one. It is a perfectly good red, and I did not ask for it.',
          'tab.tachash': 'That is the outside one. You have started with the hat.', 'tab.linen': 'That is mine. It is lovely. Put it out of your mind for now.',
        },
        wrongAny: 'That is {name}. Very nice, I am sure. Not cloth.', nothing: 'You are pointing at the desert.',
        list: ['tab.goat', 'tab.tachash', 'tab.court', 'tab.linen', 'tab.pins', 'tab.ram'],
        hints: ['Look where the edges step back, one above the other, like a man wearing all his coats.', 'From the outside in: blue-grey hide, red skins, dark goats’ hair, then linen underneath.', 'Here, use the list. I will say nothing. It took me years as well.'],
      },
      after: [
        { by: O, say: 'You know that people brought too much? For all of it. They had to be told to stop.' },
        { quote: 'EXO 36:7' },
        { by: O, say: 'I have been told to stop as well, but that was talking.' },
        { you: [
          { say: 'It’s beautiful work.', then: [{ by: O, say: 'There is one crooked stitch in it. I will not tell you where.' }, { by: O, say: 'Third curtain.' }] },
          { say: 'Will anybody see the linen?', then: [{ by: O, say: 'From inside, looking up. So lie down, if you get the chance. I did.' }] },
        ] },
        { by: O, say: 'Now go to Ithamar. He is walking in circles, and he keeps treading on my shadow.' },
      ],
      skip: [{ by: O, say: 'It is all right. I will describe them to you instead. Sit down. Are you comfortable?' }],
      fact: { basis: 'stated', refs: ['EXO 26:1-14'], text: 'The four layers are in the text. The size of the top two is not. Nobody is certain what tahash means: this translation has sea cow hides here and sealskin in Numbers.' },
    },
    {
      id: 'hook', who: I, title: 'The missing hook', task: 'Find Ithamar’s hook',
      before: [
        { by: I, say: 'Nobody leaves the camp.' },
        { you: [
          { say: 'It’s a wilderness.', then: [{ by: I, say: 'Then they will be easy to see.' }] },
          { say: 'It’s one hook.', then: [{ by: I, say: 'It was one hook. Now it is no hooks. That is a different number.' }] },
        ] },
        { by: I, say: 'I had it at sunrise. I am certain, because I counted it.' },
        { by: I, say: 'Ask the porter, the woman at the basin and Oholiab. Do not let them see that it is serious.' },
        { you: [
          { say: 'Is it serious?', then: [{ by: I, say: 'It is silver.' }] },
          { say: 'I’ll look casual.', then: [{ by: I, say: 'Do not do whatever you are doing with your face.' }] },
        ] },
      ],
      job: {
        kind: 'ask', prompt: 'Ask the three of them. Then tell Ithamar where the hook is.',
        people: [
          { who: P, then: [
            { by: P, say: 'A hook? I’m carrying a talent of silver. If there were a hook on me, I’d find out next week.' },
            { by: P, say: 'He had it this morning. He was pointing it at my tent pegs and counting. Then I said hello, and he had to start again.' }] },
          { who: M, then: [
            { by: M, say: 'He came by at sunrise to wash his hands. He looked in the basin, and I thought, well, look at you.' },
            { by: M, say: 'Something shining beside his face. I thought he’d made an effort.' }] },
          { who: O, then: [
            { by: O, say: 'He walked past me with a reed pen behind one ear and silver behind the other.' },
            { by: O, say: 'I took it for fashion. I was about to say something kind.' }] },
        ],
        answers: [
          { say: 'The porter has it.', then: [{ by: I, say: 'I have searched the porter. It took most of the morning, and he laughed the whole time.' }] },
          { say: 'It fell in the basin.', then: [{ by: I, say: 'She says that there is nothing in there except her own face. I did not know how to write that down.' }] },
          { say: 'It’s behind your ear.', right: true, then: [{ by: I, say: 'I looked behind my ear. There is a pen.' }, { you: [{ say: 'The other ear.', then: [] }] }] },
        ],
        hints: ['Start with the porter. He sees everybody, because everybody has to walk around him.', 'You have heard three people. All three were talking about my head. I do not see why.', 'Two ears. One pen. I am sure it is nothing. Say whatever you are thinking.'],
      },
      after: [
        { by: I, say: 'I counted the hooks twice.' },
        { by: I, say: 'I did not count myself.' },
        { you: [
          { say: 'Shall I write that down?', then: [{ by: I, say: 'Yes.' }, { by: I, say: 'No.' }] },
          { say: 'Nobody needs to know.', then: [{ by: I, say: 'Oholiab knows. By tonight there will be an embroidery of it.' }] },
        ] },
        { by: I, say: 'Bezalel wants you inside. Wash first. And you did not hear it from me, but that was well counted.' },
      ],
      skip: [{ by: I, say: 'I shall retrace my steps. I have them written down. There were 4,016.' }],
      fact: { basis: 'conjecture', refs: ['EXO 38:21', 'EXO 27:10'], text: 'Ithamar kept the accounts and the pillars had silver hooks. Nobody records that he ever lost one.' },
    },
    {
      id: 'room', who: B, title: 'The holy place', task: 'Help Bezalel set the room',
      before: [
        { by: B, say: 'Come in. Mind the lampstand.' },
        { by: B, say: 'It is one piece. One talent, hammered. There is no spare.' },
        { quote: 'EXO 37:22' },
        { you: [
          { say: 'How long did it take?', back: true, then: [{ by: B, say: 'Yes.' }] },
          { say: 'Did you ever drop it?', back: true, then: [{ by: B, say: 'Only when asleep.' }] },
          { say: 'What do you need?', then: [{ by: B, say: 'Another pair of hands. Clean ones. Those will do.' }] },
        ] },
        { by: B, say: 'Moses lights the lamps. We only make sure that they are facing the right way.' },
      ],
      job: {
        kind: 'room', prompt: 'Turn the seven lamps to face the table, across the room to the north.', prompt2: 'Lay the twelve loaves in two rows.', ref: 'LEV 24:6', start: [2, 0, 3, 1, 0, 2, 3],
        turned: 'Good. The light goes across, to the table. Now the bread.',
        crowded: 'Seven in that one. Ithamar will come in, and he will look at it, and he will not say anything.',
        hints: ['Look at where the spouts point. Then look at where the table is.', 'All seven the same way, across the room. Then half the bread to each row.', 'Every lamp to the table. Six loaves and six. Take your time. It is a good room to be slow in.'],
      },
      after: [
        { quote: 'LEV 24:6' },
        { by: B, say: 'Six and six. The table is two cubits long and the loaves are not small, so they go upwards.' },
        { by: B, say: 'The ark is behind the veil. I made that too.' },
        { go: 't-most' },
        { you: [
          { say: 'You finished the parts that nobody will see.', then: [{ by: B, say: 'Yes.' }] },
          { say: 'Will you miss it?', then: [{ by: B, say: 'It was never mine.' }] },
        ] },
        { by: B, say: 'After today only the priests come in here. You and I had the one morning.' },
        { by: B, say: 'Come on. We should be outside.' },
      ],
      skip: [{ by: B, say: 'Stand with me, then. That is also useful.' }],
      fact: { basis: 'stated', refs: ['EXO 40:22-25', 'LEV 24:5-6', 'EXO 25:37'], text: 'The lamps give light to the space in front of the stand, and the table stood opposite. Leviticus puts the twelve loaves in two rows of six. Twelve large loaves would not lie flat on that table, so the model stacks them.' },
    },
  ],

  ending: [
    { go: 't-altar' },
    { hush: true },
    { note: 'Outside, everybody has stopped work.' },
    { cloud: 1 },
    { quote: 'EXO 40:34' },
    { quote: 'EXO 40:35' },
  ],

  // what people say when you stop for a word between jobs
  chat: {
    [P]: ['Gershon went past just now. They waved. You can wave when you’re carrying cloth.', 'Ithamar counted the pegs again. They’re pegs. They’re in the ground.', 'You get used to the weight. No. You get used to being shorter.'],
    [I]: ['Do not lean on that. I have only just counted it.', 'Seventy talents of bronze, and 2,400 shekels. I like to say it when I wake up.', 'Somebody has moved a bucket.'],
    [M]: ['Back again? The nose is much better.', 'Bezalel came to look at the basin. He said, “Hm.” I’ve been living on that for a week.', 'They ask me if it was hard to give up. It was a mirror. I knew what was in it.'],
    [O]: ['Scarlet is not red. I will not be taking questions.', 'Is that thread on your sleeve? Is it mine?', 'I dreamed in purple again. It ran.'],
    [B]: ['Hm.', 'Good light in here.', 'If you are not sure, do not hit it.'],
  },
};
