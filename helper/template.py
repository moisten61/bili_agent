import jinja2


def format_template(template: str, data: dict[str, str]) -> str:
    return jinja2.Template(template).render(data)
