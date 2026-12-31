# SkillVerify v2
Users verify skills through timed, server-scored quizzes. Anyone can filter verified users by skill.

Inspired by the team project [Skill_Verify](https://github.com/StarBoy200614/Skill_Verify). This is a new, smaller implementation.

## Run
    pip install -r requirements.txt
    python app.py          # http://127.0.0.1:5000

## Test
    python -m pytest

## Known limits
Quiz answers can be looked up, login and quiz attempts are not rate limited, and there are only 15 questions.
