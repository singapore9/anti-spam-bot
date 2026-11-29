FROM public.ecr.aws/lambda/python:3.14

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt --target ${LAMBDA_TASK_ROOT}

COPY main.py commands.py storage.py config.py spam_ai.py ${LAMBDA_TASK_ROOT}/

CMD ["main.lambda_handler"]
