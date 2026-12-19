import random

while True:
    secret = random.randint(1, 100)
    attempts = 0

    print("\nI'm thinking of a number between 1 and 100.")
    print("Type 'quit' anytime to exit.")

    while True:
        answer = input("Your guess: ").strip()

        if answer.lower() == "quit":
            print("Thanks for playing!")
            raise SystemExit

        try:
            guess = int(answer)
        except ValueError:
            print("Please enter a whole number.")
            continue

        if not 1 <= guess <= 100:
            print("Choose a number between 1 and 100.")
            continue

        attempts += 1

        if guess < secret:
            print("Too low! Try higher.")
        elif guess > secret:
            print("Too high! Try lower.")
        else:
            print(f"You got it in {attempts} guesses!")
            break

    if input("Play again? (yes/no): ").strip().lower() not in ("yes", "y"):
        print("Thanks for playing!")
        break