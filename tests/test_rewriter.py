"""Offline QA for the rewriter contract using a mocked OpenAI completion."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.config import CHAT_MODEL
from src.rewriter import QueryRewriter, RewriteResult
from src.schemas import ConversationTurn


def mocked_client(query):
    message = SimpleNamespace(parsed=RewriteResult(query=query))
    client = Mock()
    client.chat.completions.parse.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=message)]
    )
    return client


def test_contextual_pronoun_resolution_uses_kubernetes_worker_history():
    client = mocked_client("What are the minimum system requirements for Kubernetes worker nodes?")
    history = [
        ConversationTurn(
            original_query="Tell me about Kubernetes Worker Nodes.",
            rewritten_query="What are the standards for Kubernetes Worker Nodes?",
        )
    ]

    rewritten = QueryRewriter(client).rewrite("What are their minimum system requirements?", history)

    assert rewritten == "What are the minimum system requirements for Kubernetes worker nodes?"
    request = client.chat.completions.parse.call_args.kwargs
    assert request["model"] == CHAT_MODEL
    assert request["timeout"] == 10.0
    assert "replace the reference explicitly" in request["messages"][0]["content"]
    payload = json.loads(request["messages"][1]["content"])
    assert payload["latest_question"] == "What are their minimum system requirements?"
    assert payload["history"] == [history[0].model_dump()]


def test_rewriter_preserves_literal_identifiers():
    question = "Does `eks-platform` v5.2.0 support 1.33 in 10.40.0.0/16 with vpc-0abc?"
    client = mocked_client("Check `eks-platform` v5.2.0 support for 1.33 in 10.40.0.0/16 with vpc-0abc.")
    rewritten = QueryRewriter(client).rewrite(question)
    assert all(
        identifier in rewritten
        for identifier in ("eks-platform", "v5.2.0", "1.33", "10.40.0.0/16", "vpc-0abc")
    )


def test_rewriter_rejects_changed_identifier_and_empty_output():
    with pytest.raises(ValueError, match="technical identifier"):
        QueryRewriter(mocked_client("Check vpc-0def.")).rewrite("Check vpc-0abc.")
    with pytest.raises(ValueError, match="invalid query"):
        QueryRewriter(mocked_client(" ")).rewrite("How do I roll back?")


def test_rewrite_preserves_qualified_resource_names_and_prerelease_versions():
    question = "Check worker-api.prod/health and v1.9.0-rc.1."
    rewritten = "How do I check worker-api.prod/health and v1.9.0-rc.1?"
    assert QueryRewriter(mocked_client(rewritten)).rewrite(question) == rewritten


@pytest.mark.parametrize(
    ("question", "rewritten"),
    [
        ("Can I use Terraform 1.9?", "Can I use Terraform 1.9.2?"),
        ("Check 10.40.0.0/16", "Check 10.40.0.0/160"),
        ("Install azure-vnet", "Install aws-vnet"),
        ("Use --force", "Use --force-with-lease"),
    ],
)
def test_rewriter_rejects_expanded_or_replaced_identifiers(question, rewritten):
    with pytest.raises(ValueError, match="technical identifier"):
        QueryRewriter(mocked_client(rewritten)).rewrite(question)


def test_rewriter_sends_only_six_most_recent_turns():
    client = mocked_client("Check the worker requirements.")
    history = [
        ConversationTurn(original_query=f"Turn {n}", rewritten_query=f"Question {n}")
        for n in range(10)
    ]
    QueryRewriter(client).rewrite("Check the worker requirements.", history)
    request = client.chat.completions.parse.call_args.kwargs
    payload = json.loads(request["messages"][1]["content"])
    assert payload["history"] == [turn.model_dump() for turn in history[-6:]]
