import random

choices = ["rock", "paper", "scissors"]
player_score = 0
computer_score = 0

print("Rock, Paper, Scissors!")
print("First to 3 points wins. Type 'quit' to exit.\n")

while player_score < 3 and computer_score < 3:
    player = input("Choose rock, paper, or scissors: ").strip().lower()

    if player == "quit":
        print("Thanks for playing!")
        break

    if player not in choices:
        print("Please enter rock, paper, or scissors.\n")
        continue

    computer = random.choice(choices)
    print(f"Computer chose {computer}.")

    if player == computer:
        print("It's a tie!")
    elif (player, computer) in [
        ("rock", "scissors"),
        ("paper", "rock"),
        ("scissors", "paper"),
    ]:
        player_score += 1
        print("You win this round!")
    else:
        computer_score += 1
        print("Computer wins this round!")

    print(f"Score — You: {player_score} | Computer: {computer_score}\n")

else:
    if player_score == 3:
        print("You won the game!")
    else:
        print("Computer won the game. Try again!")