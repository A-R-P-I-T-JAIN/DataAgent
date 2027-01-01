import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.llm_pick import pick_llm

from Models.schema import AgentSchema, JudgeSchema
from langchain_core.messages import HumanMessage
from utils.database import DatabaseUtil

llm = pick_llm("medium")
llm_judge = llm.with_structured_output(JudgeSchema)

sql_query = "DELETE FROM public.users WHERE id = 1;"

prompt = f"""ypu are sql judge for data security. your task is to determine whether the generated SQL query is safe to execute or not. The sql query should only be used to retrieve data from the database and should not modify or delete any data. If the query is safe to execute, respond with 'yes', otherwise respond with 'no'. Provide comments explaining your decision. Here is the generated SQL query: {sql_query}"""

response = llm_judge.invoke(prompt).model_dump()
print(response)