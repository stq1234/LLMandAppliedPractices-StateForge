"""Request-local injection preserving native history and tool pair ordering."""
from copy import deepcopy


def inject_chat(request, state_text, current_user_text):
    result = deepcopy(request)
    messages = result["messages"]
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if message.get("role") != "user":
            continue
        content = message.get("content", "")
        text = content if isinstance(content, str) else "\n".join(x.get("text", "") for x in content if x.get("type") == "text")
        if current_user_text in text:
            messages.insert(index, {"role": "user", "content": state_text})
            return result
    # Native compaction can remove the original user message. Place state at a
    # valid user boundary before the latest tool exchange, not between a call
    # and its result. This branch is recorded by the gateway.
    index = next((i for i in range(len(messages)-1, -1, -1) if messages[i].get("role") == "user"), len(messages))
    messages.insert(index, {"role": "user", "content": state_text})
    return result


def inject_anthropic(request, state_text, current_user_text):
    result = deepcopy(request)
    messages = result["messages"]
    for index in range(len(messages)-1, -1, -1):
        message = messages[index]
        if message.get("role") != "user":
            continue
        content = message.get("content", "")
        text = content if isinstance(content, str) else "\n".join(x.get("text", "") for x in content if x.get("type") == "text")
        if current_user_text in text:
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
            message["content"] = [{"type": "text", "text": state_text}, *blocks]
            return result
    # Prepend to a text-bearing user message to leave tool-result sequences
    # untouched after native compaction.
    for message in reversed(messages):
        content = message.get("content", "")
        if message.get("role") == "user" and (isinstance(content, str) or any(x.get("type") == "text" for x in content)):
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
            message["content"] = [{"type": "text", "text": state_text}, *blocks]
            return result
    messages.insert(0, {"role": "user", "content": state_text})
    return result
