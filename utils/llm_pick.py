from langchain_groq import ChatGroq
from dotenv import load_dotenv
load_dotenv() 

def pick_llm(level : str):
    """ picks the model based on the question defficulty"""
    
    if level.lower() == "low":
        llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0);
    elif level.lower() == "medium":
        llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0);
    elif level.lower() == "high":
        llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0);
    else:
        raise ValueError("Invalid level. Please choose from 'low', 'medium', or 'high'.")
    
    return llm

