from collections.abc import Mapping
from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environment import EnvironmentConfig
from infra.config.environments import GLOBAL_REGION
from infra.stacks.platform_global_stack import PlatformGlobalStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import TEST_ACCOUNT, TEST_ZONE_ID, create_config, create_waf

pytestmark = pytest.mark.infra

MANAGED_GROUPS = (
    "AWSManagedRulesAmazonIpReputationList",
    "AWSManagedRulesKnownBadInputsRuleSet",
    "AWSManagedRulesCommonRuleSet",
)


def _synth(config: EnvironmentConfig) -> Template:
    stack = PlatformGlobalStack(
        create_app(),
        f"PlatformGlobal-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=GLOBAL_REGION),
    )
    return Template.from_stack(stack)


def _rules(template: Template) -> dict[str, Mapping[str, Any]]:
    acls = template.find_resources("AWS::WAFv2::WebACL")
    assert len(acls) == 1
    (acl,) = acls.values()
    return {rule["Name"]: rule for rule in acl["Properties"]["Rules"]}


def _ip_set_ids(template: Template) -> dict[str, str]:
    return {res["Properties"]["Name"]: logical_id for logical_id, res in template.find_resources("AWS::WAFv2::IPSet").items()}


@pytest.fixture
def stack() -> PlatformGlobalStack:
    return PlatformGlobalStack(
        create_app(),
        "PlatformGlobal-development",
        environment_config=create_config(),
        env=Environment(account=TEST_ACCOUNT, region=GLOBAL_REGION),
    )


@pytest.fixture
def template(stack: PlatformGlobalStack) -> Template:
    return Template.from_stack(stack)


@pytest.fixture
def waf_template() -> Template:
    return _synth(
        create_config(
            waf=create_waf(
                enabled=True,
                origin_verify="insert",
                rate_limit=1000,
                rate_window_sec=300,
                blocked_ipv4=("203.0.113.0/24",),
                blocked_ipv6=("2001:db8::/32",),
            )
        )
    )


@pytest.fixture
def plain_waf_template() -> Template:
    return _synth(create_config(waf=create_waf(enabled=True, origin_verify="off", rate_limit=500, rate_window_sec=600)))


@pytest.fixture
def counting_waf_template() -> Template:
    return _synth(create_config(waf=create_waf(enabled=True, origin_verify="insert", rules_action="count")))


def _only_logical_id(template: Template, resource_type: str) -> str:
    resources = template.find_resources(resource_type)
    assert len(resources) == 1
    return next(iter(resources))


def test_stack_lives_in_us_east_1(stack: PlatformGlobalStack) -> None:
    assert stack.region == "us-east-1"


def test_zone_is_imported_not_created(template: Template) -> None:
    template.resource_count_is("AWS::Route53::HostedZone", 0)


def test_wildcard_certificate_covers_zone_and_apex(template: Template) -> None:
    template.resource_count_is("AWS::CertificateManager::Certificate", 1)
    template.has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {
            "DomainName": "*.dev.example.com",
            "SubjectAlternativeNames": ["dev.example.com"],
            "ValidationMethod": "DNS",
            # CDK drops the wildcard entry: it shares the apex validation record
            "DomainValidationOptions": [{"DomainName": "dev.example.com", "HostedZoneId": TEST_ZONE_ID}],
        },
    )


def test_publishes_the_certificate_arn(template: Template) -> None:
    certificate = _only_logical_id(template, "AWS::CertificateManager::Certificate")
    template.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Name": "/avila-labs/development/cdk-platform-infra/acm/wildcard-certificate-arn",
            "Type": "String",
            "Value": {"Ref": certificate},
        },
    )


def test_publishes_the_web_acl_arn_where_web_subscriptions_reads_it(
    waf_template: Template,
) -> None:
    web_acl = _only_logical_id(waf_template, "AWS::WAFv2::WebACL")
    waf_template.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Name": "/avila-labs/development/cdk-platform-infra/waf/amplify-web-acl-arn",
            "Type": "String",
            "Value": {"Fn::GetAtt": [web_acl, "Arn"]},
        },
    )


def test_certificate_is_tagged(template: Template) -> None:
    template.has_resource_properties(
        "AWS::CertificateManager::Certificate",
        {
            "Tags": Match.array_with(
                [
                    {"Key": "Environment", "Value": "DEVELOPMENT"},
                    {"Key": "ManagedBy", "Value": "cdk"},
                    {"Key": "Project", "Value": "cdk-platform-infra"},
                ]
            )
        },
    )


# --- Origin-verify secret ---


def test_origin_secret_is_generated_replicated_and_retained(template: Template) -> None:
    template.resource_count_is("AWS::SecretsManager::Secret", 1)
    template.has_resource(
        "AWS::SecretsManager::Secret",
        {
            "Properties": Match.object_like(
                {
                    "Name": "avila-labs/development/cdk-platform-infra/waf/origin-verify",
                    "Description": ("Value of the x-amzn-waf-origin-verify header added by the Amplify web ACL"),
                    "GenerateSecretString": {"PasswordLength": 64, "ExcludePunctuation": True},
                    "ReplicaRegions": [{"Region": "eu-west-1"}],
                }
            ),
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
        },
    )


def test_origin_secret_value_is_never_in_the_template(template: Template) -> None:
    secrets = template.find_resources("AWS::SecretsManager::Secret")
    assert len(secrets) == 1
    for secret in secrets.values():
        assert "SecretString" not in secret["Properties"]


# --- Amplify web ACL ---


def test_disabled_waf_creates_no_web_acl_and_publishes_none_as_its_arn(template: Template) -> None:
    template.resource_count_is("AWS::WAFv2::WebACL", 0)
    template.resource_count_is("AWS::WAFv2::IPSet", 0)
    names = [res["Properties"]["Name"] for res in template.find_resources("AWS::SSM::Parameter").values()]
    assert sorted(names) == [
        "/avila-labs/development/cdk-platform-infra/acm/wildcard-certificate-arn",
        "/avila-labs/development/cdk-platform-infra/waf/amplify-web-acl-arn",
    ]
    template.has_resource_properties(
        "AWS::SSM::Parameter",
        {
            "Name": "/avila-labs/development/cdk-platform-infra/waf/amplify-web-acl-arn",
            "Type": "String",
            "Value": "none",
        },
    )


def test_web_acl_inserts_the_secret_as_a_dynamic_reference(waf_template: Template) -> None:
    secret = _only_logical_id(waf_template, "AWS::SecretsManager::Secret")
    waf_template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {
            "DefaultAction": {
                "Allow": {
                    "CustomRequestHandling": {
                        "InsertHeaders": [
                            {
                                "Name": "origin-verify",
                                "Value": {
                                    "Fn::Join": [
                                        "",
                                        [
                                            "{{resolve:secretsmanager:",
                                            {"Ref": secret},
                                            ":SecretString:::}}",
                                        ],
                                    ]
                                },
                            }
                        ]
                    }
                }
            }
        },
    )


def test_web_acl_is_cloudfront_scoped(waf_template: Template) -> None:
    waf_template.has_resource_properties(
        "AWS::WAFv2::WebACL",
        {
            "Name": "amplify-development",
            "Scope": "CLOUDFRONT",
            "VisibilityConfig": {
                "CloudWatchMetricsEnabled": True,
                "MetricName": "amplify-development",
                "SampledRequestsEnabled": True,
            },
        },
    )


def test_rules_are_evaluated_in_order(waf_template: Template) -> None:
    ordered = sorted(_rules(waf_template).values(), key=lambda rule: rule["Priority"])
    assert [(rule["Priority"], rule["Name"]) for rule in ordered] == [
        (0, "BlockSpoofedWafHeaders"),
        (1, "BlockedIps"),
        (2, "RateLimitPerIp"),
        (3, "AWSManagedRulesAmazonIpReputationList"),
        (4, "AWSManagedRulesKnownBadInputsRuleSet"),
        (5, "AWSManagedRulesCommonRuleSet"),
    ]


def test_spoofed_waf_headers_are_blocked_by_name(waf_template: Template) -> None:
    rule = _rules(waf_template)["BlockSpoofedWafHeaders"]
    assert rule["Action"] == {"Block": {}}
    assert rule["Statement"]["ByteMatchStatement"] == {
        "FieldToMatch": {
            "Headers": {
                "MatchPattern": {"All": {}},
                "MatchScope": "KEY",
                "OversizeHandling": "MATCH",
            }
        },
        "PositionalConstraint": "STARTS_WITH",
        "SearchString": "x-amzn-waf-",
        "TextTransformations": [{"Priority": 0, "Type": "LOWERCASE"}],
    }


def test_origin_verify_off_adds_neither_header_nor_spoof_rule(
    plain_waf_template: Template,
) -> None:
    plain_waf_template.has_resource_properties("AWS::WAFv2::WebACL", {"DefaultAction": {"Allow": {}}})
    priorities = {name: rule["Priority"] for name, rule in _rules(plain_waf_template).items()}
    assert "BlockSpoofedWafHeaders" not in priorities
    # the other rules keep their priorities
    assert priorities["BlockedIps"] == 1


def test_ip_sets_are_cloudfront_scoped_and_hold_the_configured_addresses(
    waf_template: Template,
) -> None:
    ip_sets = {
        res["Properties"]["Name"]: (
            res["Properties"]["Scope"],
            res["Properties"]["IPAddressVersion"],
            res["Properties"]["Addresses"],
        )
        for res in waf_template.find_resources("AWS::WAFv2::IPSet").values()
    }

    assert ip_sets == {
        "amplify-development-blocked-ipv4": ("CLOUDFRONT", "IPV4", ["203.0.113.0/24"]),
        "amplify-development-blocked-ipv6": ("CLOUDFRONT", "IPV6", ["2001:db8::/32"]),
    }


def test_blocked_ips_rule_blocks_both_ip_sets(waf_template: Template) -> None:
    ip_sets = _ip_set_ids(waf_template)
    rule = _rules(waf_template)["BlockedIps"]
    assert rule["Action"] == {"Block": {}}
    statements = rule["Statement"]["OrStatement"]["Statements"]
    assert [s["IPSetReferenceStatement"]["Arn"] for s in statements] == [
        {"Fn::GetAtt": [ip_sets["amplify-development-blocked-ipv4"], "Arn"]},
        {"Fn::GetAtt": [ip_sets["amplify-development-blocked-ipv6"], "Arn"]},
    ]


def test_rate_limit_rule_blocks_per_ip_outside_build_assets_over_the_configured_window(waf_template: Template) -> None:
    rule = _rules(waf_template)["RateLimitPerIp"]
    assert rule["Action"] == {"Block": {}}
    assert rule["Statement"]["RateBasedStatement"] == {
        "Limit": 1000,
        "AggregateKeyType": "IP",
        "EvaluationWindowSec": 300,
        "ScopeDownStatement": {
            "NotStatement": {
                "Statement": {
                    "ByteMatchStatement": {
                        "FieldToMatch": {"UriPath": {}},
                        "PositionalConstraint": "STARTS_WITH",
                        "SearchString": "/_next/static/",
                        "TextTransformations": [{"Priority": 0, "Type": "NONE"}],
                    }
                }
            }
        },
    }


def test_counting_rules_count_the_rate_limit_and_every_managed_group(counting_waf_template: Template) -> None:
    rules = _rules(counting_waf_template)

    assert rules["RateLimitPerIp"]["Action"] == {"Count": {}}
    for group in MANAGED_GROUPS:
        assert rules[group]["OverrideAction"] == {"Count": {}}


def test_counting_rules_still_block_spoofed_headers_and_listed_ips(counting_waf_template: Template) -> None:
    rules = _rules(counting_waf_template)

    assert rules["BlockSpoofedWafHeaders"]["Action"] == {"Block": {}}
    assert rules["BlockedIps"]["Action"] == {"Block": {}}


def test_rate_limit_and_window_come_from_the_config(plain_waf_template: Template) -> None:
    statement = _rules(plain_waf_template)["RateLimitPerIp"]["Statement"]["RateBasedStatement"]
    assert (statement["Limit"], statement["EvaluationWindowSec"]) == (500, 600)


def test_managed_groups_keep_their_own_actions(waf_template: Template) -> None:
    rules = _rules(waf_template)
    for group in MANAGED_GROUPS:
        rule = rules[group]
        assert rule["OverrideAction"] == {"None": {}}
        assert "Action" not in rule
        statement = rule["Statement"]["ManagedRuleGroupStatement"]
        assert (statement["VendorName"], statement["Name"]) == ("AWS", group)


def test_common_rule_set_only_counts_body_size(waf_template: Template) -> None:
    rules = _rules(waf_template)
    common = rules["AWSManagedRulesCommonRuleSet"]["Statement"]["ManagedRuleGroupStatement"]
    assert common["RuleActionOverrides"] == [{"Name": "SizeRestrictions_BODY", "ActionToUse": {"Count": {}}}]
    for group in MANAGED_GROUPS[:2]:
        assert "RuleActionOverrides" not in rules[group]["Statement"]["ManagedRuleGroupStatement"]


def test_every_rule_emits_metrics_under_its_name(waf_template: Template) -> None:
    for name, rule in _rules(waf_template).items():
        assert rule["VisibilityConfig"] == {
            "CloudWatchMetricsEnabled": True,
            "MetricName": name,
            "SampledRequestsEnabled": True,
        }


def test_empty_ip_sets_are_still_created_with_an_explicit_empty_list(
    plain_waf_template: Template,
) -> None:
    ip_sets = plain_waf_template.find_resources("AWS::WAFv2::IPSet")
    assert len(ip_sets) == 2
    for ip_set in ip_sets.values():
        # Addresses is required by CloudFormation even when empty
        assert ip_set["Properties"]["Addresses"] == []


def test_logical_ids_never_change(waf_template: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(waf_template.to_json()["Resources"]) == {
        "AmplifyWebAcl",
        "AmplifyWebAclArnParameter64CC8735",
        "BlockedIpv4",
        "BlockedIpv6",
        "OriginVerifySecret1DED2FB3",
        "WildcardCertificate25A2E830",
        "WildcardCertificateArnParameter1860DA4D",
    }


def test_logical_ids_never_change_with_the_waf_off(template: Template) -> None:
    # Toggling the WAF must update the ARN parameter, never replace it
    assert set(template.to_json()["Resources"]) == {
        "AmplifyWebAclArnParameter64CC8735",
        "OriginVerifySecret1DED2FB3",
        "WildcardCertificate25A2E830",
        "WildcardCertificateArnParameter1860DA4D",
    }
