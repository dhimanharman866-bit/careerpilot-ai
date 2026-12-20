def determine_difficulty(score:float):
    if score>=8:
        return "hard"
    elif score>=5:
        return "medium"
    return "easy"