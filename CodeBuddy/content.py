"""All learning content for CodeBuddy: levels, quiz, code lab, robot missions, badges.

Answers live only here on the server. Pages receive questions WITHOUT answers
(see public_question) and every answer is checked by the Flask routes.
"""


def choice(qid, prompt, options, answer, hint, explanation, code=None):
    return {"id": qid, "type": "choice", "prompt": prompt, "code": code,
            "options": options, "answer": answer, "hint": hint, "explanation": explanation}


def arrange(qid, prompt, options, answer, hint, explanation, code=None):
    """options are shown mixed up; answer is the list in the correct order."""
    return {"id": qid, "type": "arrange", "prompt": prompt, "code": code,
            "options": options, "answer": answer, "hint": hint, "explanation": explanation}


def public_question(question):
    """A copy of the question that is safe to send to the browser."""
    return {k: v for k, v in question.items() if k not in ("answer", "explanation")}


def answer_matches(question, given):
    """Compare a student's answer with the stored one."""
    if question["type"] == "choice":
        return isinstance(given, str) and given == question["answer"]
    return (isinstance(given, list) and all(isinstance(x, str) for x in given)
            and given == question["answer"])


# ----------------------------------------------------------------------------
# THE EIGHT LEVELS
# ----------------------------------------------------------------------------
LEVELS = [
    {
        "id": 1, "emoji": "💻", "title": "Coding Basics",
        "short": "Find out what coding is and how computers follow instructions.",
        "intro": "Welcome, young coder! Let's find out what coding really means.",
        "explain": [
            "Coding means writing instructions that tell a computer what to do. A computer is very fast, but it is not clever on its own. It only follows the steps we give it.",
            "Computers follow instructions one step at a time, in the exact order we write them. If a step is missing or in the wrong order, the result can go wrong.",
            "A list of steps that solves a problem is called an algorithm. You use algorithms every day, like the steps for making a sandwich or tying your shoes.",
        ],
        "example_title": "Example algorithm: make a sandwich",
        "example_code": "1. Get two slices of bread\n2. Spread butter on the bread\n3. Add cheese\n4. Put the slices together",
        "example_output": None,
        "questions": [
            choice("L1Q1", "What does coding mean?",
                   ["Writing instructions for a computer", "Drawing pictures with crayons", "Turning a computer off", "Typing as fast as possible"],
                   "Writing instructions for a computer",
                   "Think about what we give to a computer so it knows what to do.",
                   "Coding is writing clear instructions that a computer can follow."),
            choice("L1Q2", "A computer gets its steps in the wrong order. What is most likely to happen?",
                   ["The result may be wrong", "The computer fixes the order by itself", "The computer gets tired", "Nothing, order never matters"],
                   "The result may be wrong",
                   "Imagine putting your shoes on before your socks.",
                   "Computers follow steps exactly, so the order really matters."),
            arrange("L1Q3", "Algorithm time! Tap the steps for brushing your teeth in the right order.",
                    ["Brush for two minutes", "Rinse your mouth", "Pick up your toothbrush", "Put toothpaste on the brush"],
                    ["Pick up your toothbrush", "Put toothpaste on the brush", "Brush for two minutes", "Rinse your mouth"],
                    "You need the brush before you can add toothpaste, and you rinse last.",
                    "Great algorithm! Each step comes in the order that makes it work."),
        ],
    },
    {
        "id": 2, "emoji": "🐍", "title": "First Program",
        "short": "Write your very first Python program with print statements.",
        "intro": "Time to meet Python and write your first program!",
        "explain": [
            "A program is a list of instructions written for a computer. We write programs in a programming language. Python is a friendly language that is easy to read.",
            "The print() command tells Python to show something on the screen. Put words inside quotation marks so Python knows they are text.",
            "Python reads your program from the top line to the bottom line, one line at a time.",
        ],
        "example_title": "Example: your first Python program",
        "example_code": 'print("Hello, CodeBuddy!")\nprint("I am learning Python.")',
        "example_output": "Hello, CodeBuddy!\nI am learning Python.",
        "questions": [
            choice("L2Q1", "What will this code show on the screen?",
                   ["Hi there", 'print("Hi there")', "Nothing", '"Hi there" with the quotation marks'],
                   "Hi there",
                   "print() shows the text inside the quotation marks, without the quotation marks.",
                   "print() shows the text on the screen. The quotation marks only tell Python it is text.",
                   code='print("Hi there")'),
            choice("L2Q2", "Predict the output of this program.",
                   ["Cat, then Dog on a new line", "Dog, then Cat", "CatDog on one line", "An error"],
                   "Cat, then Dog on a new line",
                   "Python runs the lines from top to bottom, and each print() starts a new line.",
                   "Each print() writes a new line, and the lines run in order from the top.",
                   code='print("Cat")\nprint("Dog")'),
            choice("L2Q3", "Which word fills the blank so the computer shows Welcome! on the screen?",
                   ["print", "show", "say", "write"],
                   "print",
                   "It is the command you just learned in this level.",
                   "print() is the Python command that shows text on the screen.",
                   code='____("Welcome!")'),
        ],
    },
    {
        "id": 3, "emoji": "🔁", "title": "Loops",
        "short": "Repeat instructions with for loops and while loops.",
        "intro": "Why write the same thing again and again? Let a loop do it for you!",
        "explain": [
            "Repetition means doing something more than once. In coding, a loop repeats instructions so we do not have to write them many times.",
            "A for loop repeats a set number of times. The line for i in range(3): means repeat 3 times.",
            "A while loop keeps repeating as long as something is true. Be careful: if it never becomes false, the loop never stops!",
        ],
        "example_title": "Example: a for loop and a while loop",
        "example_code": '# A for loop repeats a set number of times\nfor i in range(3):\n    print("Jump!")\n\n# A while loop repeats while something is true\ncount = 1\nwhile count <= 3:\n    print(count)\n    count = count + 1',
        "example_output": "Jump!\nJump!\nJump!\n1\n2\n3",
        "questions": [
            choice("L3Q1", "How many times does this code print Hi?",
                   ["3 times", "1 time", "2 times", "4 times"],
                   "3 times",
                   "range(3) means the loop repeats 3 times.",
                   "range(3) repeats the indented lines 3 times.",
                   code='for i in range(3):\n    print("Hi")'),
            choice("L3Q2", "What does this loop print?",
                   ["1, 2, 3 (each on a new line)", "0, 1, 2", "1, 2, 3, 4", "Just 3"],
                   "1, 2, 3 (each on a new line)",
                   "range(1, 4) starts at 1 and stops before 4.",
                   "range(1, 4) gives 1, 2 and 3. It stops just before 4.",
                   code="for i in range(1, 4):\n    print(i)"),
            choice("L3Q3", "Oh no! The last line was forgotten. What happens?",
                   ["The loop never stops", "It prints 1 and stops", "It prints 1, 2, 3", "Python fixes the mistake"],
                   "The loop never stops",
                   "count never changes, so count <= 3 is always true.",
                   "Without count = count + 1, count stays 1 forever, so the condition never becomes false.",
                   code="count = 1\nwhile count <= 3:\n    print(count)\n    # forgot: count = count + 1"),
            arrange("L3Q4", "Build a loop that prints Jump 3 times. Tap the lines in the right order.",
                    ['    print("Jump")', "for i in range(3):"],
                    ["for i in range(3):", '    print("Jump")'],
                    "The for line comes first. The indented line is what gets repeated.",
                    "The for line starts the loop and the indented line is repeated."),
        ],
    },
    {
        "id": 4, "emoji": "🤔", "title": "Conditions",
        "short": "Teach the computer to make decisions with if and else.",
        "intro": "Computers can make decisions too. Let's teach them how!",
        "explain": [
            "Decision-making means choosing what to do depending on a question. If it is raining, you take an umbrella. If it is sunny, you wear sunglasses.",
            "An if statement runs some code only when a condition is true.",
            "An if-else statement gives two choices: the if part runs when the condition is true and the else part runs when it is not.",
        ],
        "example_title": "Example: if and else",
        "example_code": 'weather = "rain"\nif weather == "sun":\n    print("Wear sunglasses")\nelse:\n    print("Take an umbrella")',
        "example_output": "Take an umbrella",
        "questions": [
            choice("L4Q1", "What does this program print?",
                   ["Big kid", "Little kid", "Nothing", "An error"],
                   "Big kid",
                   "Is 12 bigger than or equal to 10?",
                   "12 >= 10 is true, so the if part runs.",
                   code='age = 12\nif age >= 10:\n    print("Big kid")'),
            choice("L4Q2", "What does this if-else program print?",
                   ["Umbrella", "Sunglasses", "Both words", "Nothing"],
                   "Umbrella",
                   'The weather is "rain", which is not "sun". So which part runs?',
                   'The condition is false, so the else part runs.',
                   code='weather = "rain"\nif weather == "sun":\n    print("Sunglasses")\nelse:\n    print("Umbrella")'),
            choice("L4Q3", "Which symbol checks if two things are equal?",
                   ["==", "=", "=>", "!!"],
                   "==",
                   "A single = stores a value. Checking needs something longer.",
                   "== checks if two things are equal. A single = stores a value in a variable."),
        ],
    },
    {
        "id": 5, "emoji": "🧩", "title": "Logic Puzzles",
        "short": "Crack number sequences, patterns and logical riddles.",
        "intro": "Great coders are great puzzle solvers. Let's train your brain!",
        "explain": [
            "A number sequence follows a rule. Find the rule and you can find the next number.",
            "Pattern recognition means spotting something that repeats, like colours or shapes.",
            "Logical reasoning means using facts you know to work out new facts, one careful step at a time.",
        ],
        "example_title": "Example: finding the rule",
        "example_code": "Sequence: 2, 4, 6, 8, ?\nRule: add 2 each time\nNext number: 10",
        "example_output": None,
        "questions": [
            choice("L5Q1", "What number comes next? 5, 10, 15, 20, ?",
                   ["25", "30", "22", "21"], "25",
                   "How much is added each time?", "The rule is add 5, so 20 + 5 = 25."),
            choice("L5Q2", "What comes next in the pattern? 🔴 🔵 🔴 🔵 🔴 ?",
                   ["🔵", "🔴", "🟢", "🟡"], "🔵",
                   "The colours take turns.", "Red and blue take turns, so blue is next."),
            choice("L5Q3", "What number comes next? 1, 1, 2, 3, 5, ?",
                   ["8", "7", "6", "10"], "8",
                   "Add the last two numbers together.", "3 + 5 = 8. Each number is the sum of the two before it."),
            choice("L5Q4", "All cats have tails. Tom is a cat. Does Tom have a tail?",
                   ["Yes", "No", "Only sometimes", "We cannot know"], "Yes",
                   "Tom belongs to the group of cats.", "Tom is a cat and all cats have tails, so Tom has a tail."),
        ],
    },
    {
        "id": 6, "emoji": "🤖", "title": "Robot Navigator",
        "short": "Give directions to a robot and guide it to its target.",
        "intro": "Robots follow directions exactly. Can you guide this one home?",
        "explain": [
            "Directional instructions tell a robot how to move: forward, backward, turn left and turn right.",
            "A robot faces a direction. Forward moves it one square the way it faces. Turning only changes the way it faces.",
            "A robot must stay inside the grid and cannot walk through rocks. If a move is blocked, the robot stays where it is.",
        ],
        "example_title": "Example: robot commands",
        "example_code": "forward   -> move one square the way the robot faces\nbackward  -> move one square back\nleft      -> turn left, stay on the same square\nright     -> turn right, stay on the same square",
        "example_output": None,
        "robot_mission": 1,
        "questions": [
            choice("L6Q1", "A robot is facing East (right) and turns left. Which way does it face now?",
                   ["North (up)", "South (down)", "West (left)", "East (right)"], "North (up)",
                   "Picture yourself facing right, then turn to your left.",
                   "Turning left from East points the robot North."),
            choice("L6Q2", "The robot is on the right edge of the grid facing East. You press forward. What should happen?",
                   ["It stays put and tells you the way is blocked", "It leaves the grid", "It teleports to the other side", "The grid grows"],
                   "It stays put and tells you the way is blocked",
                   "A robot must never leave the grid.",
                   "Good programs check boundaries so the robot never leaves the grid."),
        ],
    },
    {
        "id": 7, "emoji": "🛠️", "title": "Code Master",
        "short": "Combine your skills, solve multi-step challenges and squash bugs.",
        "intro": "You know loops, conditions and print. Now put it all together and hunt for bugs!",
        "explain": [
            "Multi-step challenges mix several ideas, like a loop and a variable together.",
            "A bug is a mistake in a program. Debugging means finding the bug and fixing it.",
            "Common beginner bugs: a missing colon, a missing quotation mark, or the wrong capital letter. Python cares about small details!",
        ],
        "example_title": "Example: a loop with a variable",
        "example_code": "total = 0\nfor i in range(1, 4):\n    total = total + i\nprint(total)",
        "example_output": "6",
        "questions": [
            choice("L7Q1", "What does this program print?",
                   ["6", "3", "10", "0"], "6",
                   "Add up 1 + 2 + 3.",
                   "The loop adds 1, then 2, then 3 to total, so total is 6.",
                   code="total = 0\nfor i in range(1, 4):\n    total = total + i\nprint(total)"),
            choice("L7Q2", "Find the bug! What is wrong with this program?",
                   ["Line 1 is missing a colon (:)", "Line 2 should not be indented", "range cannot be used with for", "Nothing is wrong"],
                   "Line 1 is missing a colon (:)",
                   "Look at the end of the for line. Compare it with the examples.",
                   "A for line must end with a colon so Python knows the loop body comes next.",
                   code='for i in range(3)\n    print("Hi")'),
            choice("L7Q3", "Find the bug! Why does this program fail?",
                   ["print must be written in lowercase", "Hello needs no quotation marks", "The brackets are not needed", "Nothing is wrong"],
                   "print must be written in lowercase",
                   "Python cares about capital letters.",
                   "Python is case-sensitive. The command is print, not Print.",
                   code='Print("Hello")'),
            arrange("L7Q4", "Build a program that prints You win! when the score is 5 or more. Tap the lines in order.",
                    ['    print("You win!")', "if score >= 5:", "score = 5"],
                    ["score = 5", "if score >= 5:", '    print("You win!")'],
                    "Create the variable first, then check it, then print inside the if.",
                    "First store the score, then check it, then print the message inside the if."),
        ],
    },
    {
        "id": 8, "emoji": "🏆", "title": "Coding Champion",
        "short": "The final test! Prove you are a true coding champion.",
        "intro": "This is the final assessment. Use everything you have learned!",
        "explain": [
            "You have learned algorithms, print, loops, conditions, patterns, robot directions and debugging.",
            "Answer all the challenges below to become a Coding Champion and unlock your certificate.",
            "Take your time and use the hints if you need them.",
        ],
        "example_title": "Champion checklist",
        "example_code": "Algorithm  -> steps in the right order\nprint()    -> show text\nfor/while  -> repeat\nif/else    -> decide\nDebug      -> find and fix mistakes",
        "example_output": None,
        "questions": [
            choice("L8Q1", "What is an algorithm?",
                   ["A list of steps that solves a problem", "A type of robot", "A broken program", "A computer screen"],
                   "A list of steps that solves a problem",
                   "Think about the sandwich and toothbrush examples.",
                   "An algorithm is a list of steps that solves a problem."),
            choice("L8Q2", "What does this program print?",
                   ["A, A, B (each on a new line)", "A, B", "B, A, A", "A, A"],
                   "A, A, B (each on a new line)",
                   "Only the indented line is repeated. The last line runs once, after the loop.",
                   "The loop prints A two times, then B prints once.",
                   code='for i in range(2):\n    print("A")\nprint("B")'),
            choice("L8Q3", "What does this program print?",
                   ["Small", "Big", "Both words", "An error"],
                   "Small",
                   "Is 7 greater than 10?",
                   "7 > 10 is false, so the else part runs.",
                   code='x = 7\nif x > 10:\n    print("Big")\nelse:\n    print("Small")'),
            choice("L8Q4", "What number comes next? 3, 6, 9, 12, ?",
                   ["15", "14", "16", "18"], "15",
                   "Find how much is added each time.", "The rule is add 3, so 12 + 3 = 15."),
            choice("L8Q5", "Find the bug! What needs fixing?",
                   ["A closing quotation mark is missing", "print should be uppercase", "The brackets should be removed", "Nothing is wrong"],
                   "A closing quotation mark is missing",
                   "Count the quotation marks.",
                   "Text needs a quotation mark at the start and at the end.",
                   code='print("Hello)'),
        ],
    },
]

LEVEL_BY_ID = {level["id"]: level for level in LEVELS}
LEVEL_COUNT = len(LEVELS)

# ----------------------------------------------------------------------------
# QUIZ
# ----------------------------------------------------------------------------
QUIZ_QUESTIONS = [
    choice("QZ1", "What is an algorithm?",
           ["Step-by-step instructions to solve a problem", "A kind of computer game", "A broken computer", "A fast keyboard"],
           "Step-by-step instructions to solve a problem", "Think of a recipe.",
           "An algorithm is a list of steps that solves a problem."),
    choice("QZ2", "Which Python command shows text on the screen?",
           ["print()", "show()", "say()", "write()"], "print()",
           "You used it in Level 2.", "print() displays text on the screen."),
    choice("QZ3", "How many times does this program print Hi?",
           ["4 times", "3 times", "5 times", "1 time"], "4 times",
           "Look at the number inside range().", "range(4) repeats the loop 4 times.",
           code='for i in range(4):\n    print("Hi")'),
    choice("QZ4", "What does this program print?",
           ["Yes", "No", "Both", "Nothing"], "Yes",
           "Is 5 bigger than 3?", "5 > 3 is true, so Yes is printed.",
           code='if 5 > 3:\n    print("Yes")\nelse:\n    print("No")'),
    choice("QZ5", "What do we call a mistake in a program?",
           ["A bug", "A loop", "A print", "A badge"], "A bug",
           "It is also the name of a tiny insect.", "A mistake in a program is called a bug."),
    choice("QZ6", "What comes next? 5, 10, 15, 20, ?",
           ["25", "30", "24", "21"], "25",
           "The rule is add 5.", "20 + 5 = 25."),
    choice("QZ7", "What does debugging mean?",
           ["Finding and fixing mistakes", "Writing a new game", "Deleting a program", "Turning the computer off"],
           "Finding and fixing mistakes", "Think about squashing bugs.",
           "Debugging means finding and fixing mistakes in a program."),
    choice("QZ8", "Which symbol starts a comment in Python?",
           ["#", "!", "?", "&"], "#",
           "It looks like a hashtag.", "A line that starts with # is a comment. Python ignores it."),
]
QUIZ_BY_ID = {q["id"]: q for q in QUIZ_QUESTIONS}

# ----------------------------------------------------------------------------
# CODE LAB (safe predefined challenges, no code is ever executed)
# ----------------------------------------------------------------------------
LAB_CHALLENGES = [
    {
        "title": "Say hello",
        "code": 'print("Hello, Coder!")\nprint("Welcome to CodeBuddy")',
        "lines": [
            ('print("Hello, Coder!")', "Shows the words Hello, Coder! on the screen."),
            ('print("Welcome to CodeBuddy")', "Shows a second line of text underneath."),
        ],
        "question": choice("LAB1", "Predict the output of this program.",
                           ["Two lines: Hello, Coder! then Welcome to CodeBuddy",
                            "One line: Hello, Coder!Welcome to CodeBuddy",
                            "print(Hello, Coder!)", "Nothing, it causes an error"],
                           "Two lines: Hello, Coder! then Welcome to CodeBuddy",
                           "Each print() starts a new line.",
                           "Each print() writes its own line, in order."),
    },
    {
        "title": "Add it up",
        "code": "total = 0\nfor number in range(1, 4):\n    total = total + number\nprint(total)",
        "lines": [
            ("total = 0", "Makes a box called total that starts at 0."),
            ("for number in range(1, 4):", "Repeats for number = 1, then 2, then 3."),
            ("    total = total + number", "Adds the current number to total."),
            ("print(total)", "Shows the final total after the loop."),
        ],
        "question": arrange("LAB2", "Put the lines in order so the program adds 1 + 2 + 3 and prints the total.",
                            ["print(total)", "    total = total + number", "total = 0", "for number in range(1, 4):"],
                            ["total = 0", "for number in range(1, 4):", "    total = total + number", "print(total)"],
                            "Start the total first. Show it last.",
                            "Set up total, loop to add each number, then print the answer."),
    },
    {
        "title": "Even or odd?",
        "code": 'number = 8\nif number % 2 == 0:\n    print("Even")\nelse:\n    print("Odd")',
        "lines": [
            ("number = 8", "Stores the number 8."),
            ("if number % 2 == 0:", "% gives the remainder after dividing. If dividing by 2 leaves 0, the number is even."),
            ('    print("Even")', "Runs when the remainder is 0."),
            ('    print("Odd")', "Runs (in the else part) when the remainder is not 0."),
        ],
        "question": choice("LAB3", "What does this program print?",
                           ["Even", "Odd", "8", "Nothing"], "Even",
                           "8 divided by 2 leaves no remainder.",
                           "8 % 2 is 0, so the if part runs and prints Even."),
    },
    {
        "title": "Points counter",
        "code": 'name = "Sam"\npoints = 5\npoints = points + 2\nprint(name, points)',
        "lines": [
            ('name = "Sam"', "Stores the word Sam in a variable called name."),
            ("points = 5", "Stores the number 5 in a variable called points."),
            ("points = points + 2", "Takes the old points, adds 2 and stores the new value."),
            ("print(name, points)", "Shows the name and the points on one line."),
        ],
        "question": choice("LAB4", "What does this program print?",
                           ["Sam 7", "Sam 5", "Sam 2", "name 7"], "Sam 7",
                           "5 + 2 = ?", "points starts at 5, then becomes 7, so Sam 7 is printed."),
    },
    {
        "title": "Countdown",
        "code": 'for i in range(3, 0, -1):\n    print(i)\nprint("Go!")',
        "lines": [
            ("for i in range(3, 0, -1):", "Starts at 3 and counts down by 1. It stops before 0."),
            ("    print(i)", "Shows the current number."),
            ('print("Go!")', "Runs once after the loop has finished."),
        ],
        "question": choice("LAB5", "What does this program print?",
                           ["3, 2, 1, Go! (each on a new line)", "1, 2, 3, Go!", "3, 2, 1, 0, Go!", "Go!, 3, 2, 1"],
                           "3, 2, 1, Go! (each on a new line)",
                           "The -1 means count backwards. It stops before 0.",
                           "The loop counts 3, 2, 1 and then Go! prints once."),
    },
]
for _index, _challenge in enumerate(LAB_CHALLENGES, start=1):
    _challenge["id"] = _challenge["question"]["id"]
LAB_BY_ID = {c["question"]["id"]: c for c in LAB_CHALLENGES}

# ----------------------------------------------------------------------------
# ROBOT MISSIONS (x goes right, y goes down, 0,0 is the top-left square)
# ----------------------------------------------------------------------------
ROBOT_MISSIONS = {
    1: {"id": 1, "title": "Mission 1: First steps", "width": 5, "height": 5,
        "start": [0, 0], "facing": "E", "target": [3, 2], "rocks": [],
        "tip": "Turn the robot, then move it to the star."},
    2: {"id": 2, "title": "Mission 2: Rock wall", "width": 5, "height": 5,
        "start": [0, 4], "facing": "N", "target": [4, 0], "rocks": [[1, 2], [2, 2], [3, 2]],
        "tip": "Rocks block the way. Find a path around them."},
    3: {"id": 3, "title": "Mission 3: Rock maze", "width": 6, "height": 6,
        "start": [0, 5], "facing": "N", "target": [5, 0],
        "rocks": [[1, 4], [1, 3], [1, 2], [3, 5], [3, 4], [3, 3], [2, 1], [3, 1], [4, 2], [5, 2]],
        "tip": "Plan your route before you move!"},
}
ROBOT_COMMANDS = ("forward", "backward", "left", "right")
LEVEL_ROBOT_MISSION = 1  # the mission that Level 6 requires

# ----------------------------------------------------------------------------
# BADGES
# ----------------------------------------------------------------------------
BADGES = [
    {"name": "First Steps", "icon": "👣", "how": "Complete Level 1."},
    {"name": "Quiz Explorer", "icon": "🧭", "how": "Finish the quiz."},
    {"name": "Logic Master", "icon": "🧠", "how": "Complete Level 5."},
    {"name": "Robot Expert", "icon": "🤖", "how": "Solve all 3 Robot missions."},
    {"name": "Code Master", "icon": "🛠️", "how": "Complete Level 7."},
    {"name": "Coding Champion", "icon": "🏆", "how": "Complete all eight levels."},
]
