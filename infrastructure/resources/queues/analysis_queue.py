"""Durable SQS queue and dead-letter queue for asynchronous analysis jobs."""
from aws_cdk import Duration, aws_sqs as sqs
from constructs import Construct


class AnalysisQueue(Construct):
    def __init__(self, scope: Construct, construct_id: str) -> None:
        super().__init__(scope, construct_id)

        self.dead_letter_queue = sqs.Queue(
            self,
            "DeadLetterQueue",
            queue_name="cloud-instance-mapper-analysis-dlq",
            retention_period=Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
        )

        # Lambda's maximum execution time is 15 minutes. AWS recommends an SQS
        # visibility timeout of at least six times the function timeout.
        self.queue = sqs.Queue(
            self,
            "Queue",
            queue_name="cloud-instance-mapper-analysis",
            retention_period=Duration.days(4),
            visibility_timeout=Duration.seconds(5400),
            receive_message_wait_time=Duration.seconds(20),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            dead_letter_queue=sqs.DeadLetterQueue(
                queue=self.dead_letter_queue,
                max_receive_count=5,
            ),
        )
