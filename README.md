# Metagraph Agent SDK

Асинхронный Python 3.12+ SDK для хранилища Metagraph Storage OpenAPI 1.0.0 и память ИИ-агентов. Пакет содержит все 16 описанных HTTP-операций, Pydantic-модели, повторы временных ошибок, Circuit Breaker и адаптер LangGraph.

## Установка

```powershell
cd .\python_sdk
py -m pip install -e .
py -m pip install -e '.[langgraph,test]' 
```

`LangGraph` не импортируется при обычном использовании пакета.

## Краткий пример

```python
import asyncio
from metagraph_sdk import MetagraphClient, MemoryScope

async def main():
    async with MetagraphClient("http://localhost:5080") as client:
        memory = client.memory(MemoryScope(
            agentId="assistant",
            userId="alice",
        ))
        await memory.put("Пользователь предпочитает Python", kind="Semantic")
        facts = await memory.search("Python")
        print([fact.content for fact in facts])

asyncio.run(main())
```

## Тесты

```powershell
py -m pip install -e '.[test]'
py -m pytest
```

Интеграционный тест пропускается, если не задан `METAGRAPH_TEST_URL`:

```powershell
$env:METAGRAPH_TEST_URL = 'http://localhost:5080'
py -m pytest
```

## Демонстрация LangGraph

Настройте подключение и область памяти:

```powershell
$env:METAGRAPH_URL = 'http://localhost:5080'
$env:METAGRAPH_AGENT_ID = 'demo-agent'
$env:METAGRAPH_USER_ID = 'alice'
$env:METAGRAPH_SESSION_ID = 'demo-session'
$env:METAGRAPH_TASK_ID = 'language-example'
py -m pip install -e '.[langgraph]'
```

Первый процесс сохраняет факт:

```powershell
py .\examples\langgraph_demo.py remember 'Пользователь предпочитает Python'
```

Новый процесс читает тот же факт только по конфигурации области памяти:

```powershell
py .\examples\langgraph_demo.py recall
```

Замените факт на `Пользователь предпочитает JavaScript` и повторите первый и второй этапы, чтобы увидеть другой шаблон.

## TextQuery-подобный запрос

SDK может скомпилировать ограниченный XQuery-подобный текст в документированный `StructuredQueryRequest`:

```python
result = await client.query_text(
    'for $s in elements("Student") where $s.Course >= 2 '
    'return {studentId: $s.Id, name: $s.Name}',
    revision=12,
)
print(result.rows)
```

Компилятор не создаёт отдельный server route: он проверяет subset, конвертирует литералы и вызывает `/api/v1/query/structured` с точной ревизией.

## Демо контролируемой записи

Создайте предложение на текущей ревизии хранилища:

```powershell
py .\examples\langgraph_demo.py proposal-create --reason 'Create demo element' --operation CreateElement --payload '{"type":"DemoElement","attributes":{}}'
```

Команда выводит `proposalId` со статусом `Pending`. После применения или отклонения передайте этот идентификатор отдельно:

```powershell
py .\examples\langgraph_demo.py proposal-decide 'P#1' --approve
py .\examples\langgraph_demo.py proposal-decide 'P#2' --reject
```

Устаревшая базовая ревизия будет обработана SDK как `RevisionConflictError` с HTTP-статусом `409`. Демо выводит JSON-трассировку с ревизией до решения, ревизией после решения, статусом предложения и типом решения. Основные данные не меняются до отдельного approve/reject действия.

Пример трассировки конфликта:

```json
{
  "step": "proposal_decision_conflict",
  "proposalId": "P#42",
  "httpStatus": 409,
  "revisionBefore": 42,
  "revisionAfter": 43,
  "decision": "approved",
  "proposal": null
}
```

## Расхождения с контрактом

| Требование | Поддержка | Чего не хватает от сервера |
|---|---|---|
| get/update/delete/history элемента памяти | Не реализовано без маршрута-подмены | В памяти YAML есть только `PUT /api/v1/memory/items` и `POST /api/v1/memory/search`; отдельного чтения, изменения, удаления и истории записи нет |
| Удаление элемента метаграфа | Не реализовано без маршрута-подмены | В YAML нет `DELETE /api/v1/elements/{id}` |
| Текстовый XQuery-подобный запрос метаграфа | Реализован ограниченный client-side compiler в `query_text()` поверх `/api/v1/query/structured` | В YAML нет текстового маршрута; server-native MetaQuery не реализован клиентским SDK |
| Поиск памяти по `queryText` | Реализован через `POST /api/v1/memory/search` | Ничего дополнительно в SDK не требуется |
