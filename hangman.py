"""A small terminal Hangman game. Run with: python hangman.py"""

import random

WORDS = (
    "algorithm", "comet", "compiler", "galaxy", "keyboard",
    "lantern", "mystery", "pixel", "puzzle", "terminal",
)
MAX_MISTAKES = 6
HANGMAN = (
    " +---+\n     |\n     |\n     |\n    ===",
    " +---+\n O   |\n     |\n     |\n    ===",
    " +---+\n O   |\n |   |\n     |\n    ===",
    " +---+\n O   |\n/|   |\n     |\n    ===",
    " +---+\n O   |\n/|\\  |\n     |\n    ===",
    " +---+\n O   |\n/|\\  |\n/    |\n    ===",
    " +---+\n O   |\n/|\\  |\n/ \\  |\n    ===",
)


def masked_word(word, guesses):
    """Return the word with unguessed letters replaced by underscores."""
    return " ".join(letter if letter in guesses else "_" for letter in word)


def play_round():
    word = random.choice(WORDS)
    guessed = set()
    mistakes = 0

    print("\nGuess the word, one letter at a time. Type 'quit' to leave.")
    while mistakes < MAX_MISTAKES and not all(letter in guessed for letter in word):
        print(HANGMAN[mistakes])
        print(f"\nWord: {masked_word(word, guessed)}")
        print(f"Mistakes left: {MAX_MISTAKES - mistakes}")
        if guessed:
            print(f"Guessed: {', '.join(sorted(guessed))}")

        guess = input("Your letter: ").strip().lower()
        if guess == "quit":
            return False
        if len(guess) != 1 or not guess.isalpha() or not guess.isascii():
            print("Enter one letter from A to Z.")
            continue
        if guess in guessed:
            print("You already guessed that letter.")
            continue

        guessed.add(guess)
        if guess in word:
            print("Good guess!")
        else:
            mistakes += 1
            print("Nope, that letter isn't in the word.")

    if all(letter in guessed for letter in word):
        print(f"\nYou win! The word was {word}.")
    else:
        print(HANGMAN[MAX_MISTAKES])
        print(f"\nThe word was {word}. Better luck next time!")
    return True


def main():
    print("H A N G M A N")
    try:
        while play_round():
            answer = input("\nPlay again? (y/n): ").strip().lower()
            if answer not in ("y", "yes"):
                break
    except (EOFError, KeyboardInterrupt):
        print("\nThanks for playing!")
        return
    print("Thanks for playing!")


if __name__ == "__main__":
    main()
