FROM public.ecr.aws/lambda/python:3.12

# 1. Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# 2. Set working directory
WORKDIR ${LAMBDA_TASK_ROOT}

COPY pyproject.toml .

RUN uv pip install --system -r pyproject.toml


COPY src ${LAMBDA_TASK_ROOT}/src
COPY main.py ${LAMBDA_TASK_ROOT}/

# 6. Set the CMD to the Mangum handler
CMD [ "main.handler" ]
