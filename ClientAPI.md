# Client App API Standard
-------------------

Output Format: **JSON**

Input Format: **JSON**

Prepend all API endpoints with **/v1/**

-------------------
## Login information

`/login/`

Method: Post

Input:
```
    {
      "username": "_____",
       "password": "______"

    }
```
Output:
```
    {
      status: (int),
      error_message: "_____",
      student_id: (int)
    }
```
-------------------
## Student information


`/students/<id_variable>`

Method: GET

Output:
```
    {
      status: (int),
      error_message: "_____",
      fname: "_______",
      lname: "_______",
      email: "_____@____.___",
    }
```
Method: PATCH

Input:
```
    {
      fname: "_______",
      lname: "_______",
      email: "_____@____.___",
    }
```
Output:
```
    {
      status: (int),
      error_message: "_____",
    }
```
`/students/`

Method: POST

Input:
```
    {
      fname: "_______",
      lname: "_______",
      email: "_____@____.___",
    }
```
Output:
```
    {
      status: (int),
      error_message: "_____",
      student_id: (int),
    }
```
`/students/<id>/scenarios/`

Method: GET

Output:
```
  {
      status: (int),
      error_message: "_____",
      array: [
               scenario_id: (int),
             ]
  }
```
`/students/<id>/scenarios/<scenario_id>`

Method: GET

Output:
```
  {
      status: (int),
      error_message: "_____",
      name: "_____",
      progress: (enums),
      max_grade: (float),
      duedate: (datetime),
      startdata: (datetime),
      array: [
               attempt_id: (int),
             ]
  }
```
-------------------
## Scenario information

`/scenarios/`

Method: GET

Output:
```
  {
      status: (int),
      error_message: "_____",
      array: [
        scenario_id: (int),
        scenario_name: "______",
      ]
  }
```
-------------------
## Questions information

`/questions/next/`

Method: POST

Input:
```
  {

      scenario_id: (int),
      current_question_id: (int),
      answer_id: (int),
      student_id: (int),
      attempt_id: (int),
  }
```
Output:
```
  {
      status: (int),
      error_message: "_____",
      finished: (boolean),
      question_id: (int),
      question_text: "______",
      array: [
                 answer_id: (int),
                 answer_text: "______",
              ]
  }
```
-------------------
## Results information

`/results/<scenario_id>`

Method: POST

Input:
```
  {
     student_id: (int),
      attempt_id: (int),
  }
```
Output:
```
  {
      status: (int),
      error_message: "_____",
      graphic: <base64_encoded_image>
  }
```