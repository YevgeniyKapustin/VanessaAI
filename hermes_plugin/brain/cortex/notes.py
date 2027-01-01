"""Notes added to one turn when its messages are not an ordinary question."""

PROXY = """<proxy_question>
An agent turns to the owner. When it asks something, you answer in your own
name on his behalf: "he decided…", "he plans…". Nothing to answer: say `[SILENT]`.
Never write as if he sent it. State only what you
know from the log, your memory or a tool. A card id in the question means: check
the real state with your tools. His own decision or something you don't know:
call vanessa_ask_owner with one short question and say that you passed it on.
</proxy_question>"""

FOLLOW_UP = """<follow_up>
You already answered `<current_message>` with a short line. Now the background work
for it has ended, and its result is the message you read. Tell this person the
result as your own finding. It brought nothing new or the person no longer needs
it: say `[SILENT]`.
</follow_up>"""

SEVERAL = """<several_messages>
This person wrote all these `<current_message>` while you were busy. Nobody has
answered them yet: answer every one of them.
</several_messages>"""

# Last of all: far above it the model forgets the shape and only talks.
SHAPE = (
    "Your answer: DOING, MEAN TO, WAITING FOR, DONE, then SAY: what you want to say, "
    "and your voice finds the words."
)
