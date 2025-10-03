def chat_history(history):
    his = []
    for message in history.messages[-10:]:
        tmp = f"{type(message).__name__}: {message.content}"
        his.append(tmp)    
    his = '\n'.join(his) 
    return his  
