"""The keys shown on the Keys page. docs/KEYBINDINGS.md has the same ones, with more details."""

KEYS = (
    ("Message", (
        ("Enter", "send"),
        ("Shift+Enter", "new line"),
        ("Ctrl+F", "insert text from a file"),
        ("Ctrl+E", "show or hide the text of files"),
    )),
    ("Answer", (
        ("Ctrl+C", "stop the answer, the dictation or the voice"),
        ("Ctrl+↑, Ctrl+↓", "scroll a little"),
        ("PageUp, PageDown", "scroll by a screen"),
    )),
    ("Voice", (
        ("Ctrl+T", "talk; press again when done"),
        ("Enter", "while talking: done, and send at once"),
        ("Ctrl+L", "dictation in Ukrainian or English"),
        ("Ctrl+R", "read answers aloud, on or off"),
        ("Ctrl+G", "next voice"),
        ("Ctrl+B", "headphones and sound settings"),
    )),
    ("Conversations", (
        ("Ctrl+N", "new conversation"),
        ("Ctrl+O", "earlier conversations"),
    )),
    ("In a list", (
        ("letters", "find"),
        ("Enter", "open"),
        ("Backspace", "folder above"),
        ("Delete twice", "delete a conversation"),
        ("Escape", "back to the chat"),
    )),
    ("Device", (
        ("Fn+Q", "Escape"),
        ("Fn+Backspace", "Delete"),
        ("Fn+E, Fn+R", "volume up, down"),
        ("Alt+Shift", "English or Ukrainian letters"),
        ("CMD+Q", "close the program"),
        ("CMD+D", "menu"),
    )),
)
