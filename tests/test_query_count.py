from contextlib import contextmanager

from sqlalchemy import event

from app.models import Tag, Task


@contextmanager
def count_queries(session):
    engine = session.get_bind()
    statements: list[str] = []

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


def add_tasks(session, start, count):
    tags = session.query(Tag).all()
    if not tags:
        tags = [Tag(name="개인"), Tag(name="긴급")]
    session.add_all(Task(title=f"할 일 {i}", tags=tags) for i in range(start, start + count))
    session.commit()
    # 세션에 캐시된 객체를 비워 실제 조회 쿼리가 실행되도록 합니다.
    session.expunge_all()


def list_tasks_counting_queries(client, session):
    with count_queries(session) as statements:
        res = client.get("/tasks")
    assert res.status_code == 200
    return len(statements), res.json()


def test_list_tasks_query_count_is_constant(client, db_session):
    """GET /tasks의 쿼리 수가 할 일 개수와 관계없이 일정해야 합니다(N+1 회귀 방지)."""
    add_tasks(db_session, 0, 3)
    few_queries, few_body = list_tasks_counting_queries(client, db_session)

    add_tasks(db_session, 3, 27)
    many_queries, many_body = list_tasks_counting_queries(client, db_session)

    assert len(few_body) == 3
    assert len(many_body) == 30
    assert all({t["name"] for t in task["tags"]} == {"개인", "긴급"} for task in many_body)
    assert many_queries == few_queries
