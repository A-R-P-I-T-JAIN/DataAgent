import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.llm_pick import pick_llm

from Models.schema import AgentSchema, JudgeSchema
from langchain_core.messages import HumanMessage, AIMessage
from utils.database import DatabaseUtil
from langgraph.graph import StateGraph, START, END

def curate_ques(state: AgentSchema) -> AgentSchema:
    user_ques = state.user_ques
    llm = pick_llm("low")
    
    response = llm.invoke(f"curate the question: {user_ques}").content
    
    state.curated_ques = response
    state.messages = state.messages + [HumanMessage(content=f"Curated question: {response}")]
    
    return state


def prompt_query_context(state: AgentSchema) -> AgentSchema:
    
    curated_ques = state.curated_ques
    
    conn_details = {
        "host": os.getenv("host"),
        "port": os.getenv("port"),
        "database": os.getenv("database"),
        "user": os.getenv("user"),
        "password": os.getenv("password")
    }
    
    db_obj = DatabaseUtil(conn_details)
    
    schema_info = db_obj.schema_info("public")
    
    prompt = f"""
    You are an SQL analyst agent. Your task is to convert the user's natural language 
    query into Postgres SQL query that can be executed on the database. You are provided 
    with the user's original query and the schema details of the database, including
    table names, column names, data types, and sample data for each table so that 
    you can understand the structure of the database and generate an accurate SQL query.
    Unless user explicitly asks for specific number of rows, always limit the output to 10 rows.
    Note - Just generate the SQL query without any explanation or additional text because
    this query will be executed directly on the database. So, the output should be SQL
    ready to be executed without any modifications.  
    
    User's Original Query: {curated_ques}

    Database Schema Details:
    {schema_info}
    
    """   
    
    state.prompt_query_context = prompt
    
    return state

def generate_sql(state: AgentSchema) -> AgentSchema:
    
    prompt = state.prompt_query_context
    llm = pick_llm("medium")
    
    generated_sql = llm.invoke(prompt).content
    state.generated_sql_query = generated_sql
    
    return state

def is_safe_sql(state: AgentSchema) -> AgentSchema:
    sql_query = state.generated_sql_query
    
    llm = pick_llm("medium")
    llm_judge = llm.with_structured_output(JudgeSchema)
    
    prompt = f"""ypu are sql judge for data security. your task is to determine whether the generated SQL query is safe to execute or not. The sql query should only be used to retrieve data from the database and should not modify or delete any data. If the query is safe to execute, respond with 'yes', otherwise respond with 'no'. Provide comments explaining your decision. Here is the generated SQL query: {sql_query}"""
    
    response = llm_judge.invoke(prompt).model_dump()
    
    state.is_safe = response['answer']
    state.comments = response['comments']
    
    return state

def cancel_sql(state: AgentSchema) -> AgentSchema:
    
    comments = state.comments
    state.final_answer = f"The generated SQL query is not safe to execute. Comments: {comments}"
    state.messages = state.messages + [AIMessage(content=f"Final answer: {state.final_answer}")]
    
    return state
        
        
def execute_sql(state: AgentSchema) -> AgentSchema:
    
    sql_query = state.generated_sql_query
    
    conn_details = {
        "host": os.getenv("host"),
        "port": os.getenv("port"),
        "database": os.getenv("database"),
        "user": os.getenv("user"),
        "password": os.getenv("password")
    }
    
    db_obj = DatabaseUtil(conn_details)
    
    execution_result = db_obj.execute_query(sql_query)
    
    state.sql_query_execution_result = execution_result
    
    return state


def representation_node(state: AgentSchema) -> AgentSchema:
    
    curated_ques = state.curated_ques
    generated_sql_query = state.generated_sql_query
    sql_query_execution_result = state.sql_query_execution_result
    
    llm = pick_llm("medium")
    
    prompt = f"""
    You are an SQL analyst agent. Your task is to provide a final answer to the user based on the curated question, the generated SQL query, and the result of executing that SQL query on the database. You should analyze the SQL query execution result and provide a concise and informative answer to the user's original question. If the SQL query execution result is empty or does not provide relevant information, you should indicate that in your final answer. Your response should be clear, accurate, and helpful to the user.
    Here is the curated question: {curated_ques}
    Here is the generated SQL query: {generated_sql_query}
    Here is the result of executing the SQL query on the database: {sql_query_execution_result}"""
    
    response = llm.invoke(prompt).content
    
    state.final_answer = response
    state.messages = state.messages + [AIMessage(content=f"Final answer: {response}")]
    
    return state



sql_agent_graph = StateGraph(AgentSchema)

sql_agent_graph.add_node(curate_ques, name="curate", description="Curate the user's question to make it more clear and concise.")
sql_agent_graph.add_node(prompt_query_context, name="prompt_query_context", description="Prompt the user for additional context about the query.")
sql_agent_graph.add_node(generate_sql, name="generate_sql", description="Generate an SQL query based on the user's question and the provided context.")
sql_agent_graph.add_node(is_safe_sql, name="is_safe_sql", description="Determine whether the generated SQL query is safe to execute or not.")
sql_agent_graph.add_node(cancel_sql, name="cancel_sql", description="Cancel the SQL query execution if it is not safe to execute.")
sql_agent_graph.add_node(execute_sql, name="execute_sql", description="Execute the generated SQL query on the database and retrieve the results.")
sql_agent_graph.add_node(representation_node, name="representation_node", description="Provide a final answer to the user based on the curated question, the generated SQL query, and the result of executing that SQL query on the database.")

sql_agent_graph.add_edge(START, "curate_ques")
sql_agent_graph.add_edge("curate_ques", "prompt_query_context")
sql_agent_graph.add_edge("prompt_query_context", "generate_sql")
sql_agent_graph.add_edge("generate_sql", "is_safe_sql")

def is_safe_sql_condition(state: AgentSchema) -> bool:
    is_safe =  state.is_safe.lower()
    
    if is_safe == "yes":
        return "execute_sql"
    else:
        return "cancel_sql"

sql_agent_graph.add_conditional_edges(
    "is_safe_sql",
    is_safe_sql_condition,
    {
        "execute_sql": "execute_sql",
        "cancel_sql": "cancel_sql"
    }
)
sql_agent_graph.add_edge("cancel_sql", END)
sql_agent_graph.add_edge("execute_sql", "representation_node") 


if __name__== "__main__":

    sql_analyst = sql_agent_graph.compile()

    from IPython.display import display, Image
    img = Image(sql_analyst.get_graph().draw_mermaid_png())
    with open("sql_analyst_graph.png", "wb") as f:
        f.write(img.data)
        
    input_schema = {
        "messages": [],
        "user_ques": "What are the diiferent payment methods available for customers in the database?",
        "curated_ques": "",
        "prompt_query_context": "",
        "generated_sql_query": "",
        "is_safe": "no",
        "comments": "",
        "sql_query_execution_result": "",
        "final_answer": "",
    }
    
    sql_analyst_response = sql_analyst.invoke(input_schema)
    print(sql_analyst_response["messages"])