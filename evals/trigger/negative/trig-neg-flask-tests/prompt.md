---
description: Should not trigger check — flask tests
tags: [trigger, negative]
runs: 1
max_turns: 3
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
---

Write pytest unit tests for this Flask endpoint:

```python
@app.post('/signup')
def signup():
    data = request.get_json()
    if not data.get('email'):
        return {'error': 'email required'}, 400
    return {'ok': True}, 201
```
