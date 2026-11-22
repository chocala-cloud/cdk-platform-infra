from typing import Any

import pytest
from aws_cdk import Environment
from aws_cdk.assertions import Match, Template

from infra.config.environment import EnvironmentConfig
from infra.config.environments import GLOBAL_REGION
from infra.stacks.platform_auth_stack import PlatformAuthStack
from infra.stacks.platform_global_stack import PlatformGlobalStack
from tests.support.cdk_app import create_app
from tests.support.factory.config import (
    TEST_ACCOUNT,
    TEST_ZONE_ID,
    create_cognito,
    create_config,
)

pytestmark = pytest.mark.infra

USER_POOL = "ChocalaWebUserPool1E1F5885"
EMAIL_IDENTITY = "EmailIdentity7187767D"
CUSTOM_DOMAIN = "CustomDomain21DD44B6"
USER_NOTIFICATION_LOG_GROUP = "UserNotificationLogGroupA8990D6D"


def _build(config: EnvironmentConfig) -> PlatformAuthStack:
    app = create_app()
    global_stack = PlatformGlobalStack(
        app,
        f"PlatformGlobal-{config.env_slug}",
        environment_config=config,
        env=Environment(account=TEST_ACCOUNT, region=GLOBAL_REGION),
        cross_region_references=True,
    )
    return PlatformAuthStack(
        app,
        f"PlatformAuth-{config.env_slug}",
        environment_config=config,
        certificate=global_stack.certificate,
        env=Environment(account=TEST_ACCOUNT, region=config.region),
        cross_region_references=True,
    )


def _synth(config: EnvironmentConfig) -> Template:
    return Template.from_stack(_build(config))


def _parameters(template: Template) -> dict[str, Any]:
    return {
        res["Properties"]["Name"]: res["Properties"]["Value"]
        for res in template.find_resources("AWS::SSM::Parameter").values()
    }


@pytest.fixture
def dev() -> Template:
    return _synth(create_config())


@pytest.fixture
def ses() -> Template:
    return _synth(
        create_config(cognito=create_cognito(ses_email_enabled=True, email_otp_enabled=True))
    )


@pytest.fixture
def custom() -> Template:
    return _synth(create_config(cognito=create_cognito(custom_domain_enabled=True)))


def test_stack_owns_its_resources(dev: Template) -> None:
    dev.resource_count_is("AWS::Cognito::UserPool", 1)
    dev.resource_count_is("AWS::Cognito::UserPoolDomain", 1)
    dev.resource_count_is("AWS::SES::EmailIdentity", 1)
    dev.resource_count_is("AWS::Route53::RecordSet", 6)
    dev.resource_count_is("AWS::SSM::Parameter", 4)
    dev.resource_count_is("AWS::Logs::LogGroup", 1)
    dev.resource_count_is("AWS::Cognito::LogDeliveryConfiguration", 1)


def test_zone_is_imported_not_created(dev: Template) -> None:
    dev.resource_count_is("AWS::Route53::HostedZone", 0)


def test_user_pool_is_retained_and_protected_from_deletion(dev: Template) -> None:
    dev.has_resource(
        "AWS::Cognito::UserPool",
        {
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
            "Properties": Match.object_like({"DeletionProtection": "ACTIVE"}),
        },
    )


def test_user_pool_is_named_after_the_environment_on_the_essentials_plan(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {"UserPoolName": "chocala-development", "UserPoolTier": "ESSENTIALS"},
    )


def test_user_pool_signs_in_with_username_email_or_phone_ignoring_case(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "AliasAttributes": ["email", "phone_number"],
            "UsernameAttributes": Match.absent(),
            "UsernameConfiguration": {"CaseSensitive": False},
        },
    )


def test_user_pool_lets_users_sign_up(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {"AdminCreateUserConfig": {"AllowAdminCreateUserOnly": False}},
    )


def test_user_pool_requires_a_verified_email(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "Schema": [{"Name": "email", "Required": True, "Mutable": True}],
            "AutoVerifiedAttributes": ["email"],
            "UserAttributeUpdateSettings": {"AttributesRequireVerificationBeforeUpdate": ["email"]},
        },
    )


def test_user_pool_confirms_sign_up_with_a_link(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "VerificationMessageTemplate": Match.object_like(
                {
                    "DefaultEmailOption": "CONFIRM_WITH_LINK",
                    "EmailSubjectByLink": "Confirm your Chocala account",
                    "EmailMessageByLink": (
                        "Confirm your email to activate your Chocala account: "
                        "{##Confirm my email##}"
                    ),
                }
            )
        },
    )


def test_user_pool_password_policy(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "Policies": Match.object_like(
                {
                    "PasswordPolicy": {
                        "MinimumLength": 12,
                        "RequireLowercase": True,
                        "RequireUppercase": True,
                        "RequireNumbers": True,
                        "RequireSymbols": False,
                    }
                }
            )
        },
    )


def test_user_pool_offers_optional_totp_mfa_and_email_recovery(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "MfaConfiguration": "OPTIONAL",
            "EnabledMfas": ["SOFTWARE_TOKEN_MFA"],
            "AccountRecoverySetting": {
                "RecoveryMechanisms": [{"Name": "verified_email", "Priority": 1}]
            },
        },
    )


def test_user_pool_has_no_sms_role(dev: Template) -> None:
    pools = dev.find_resources("AWS::Cognito::UserPool")
    assert pools, "no user pool in the template"

    dev.resource_count_is("AWS::IAM::Role", 0)
    assert all("SmsConfiguration" not in pool["Properties"] for pool in pools.values())


def test_user_pool_sends_email_with_cognito_and_signs_in_with_password(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "EmailConfiguration": {"EmailSendingAccount": "COGNITO_DEFAULT"},
            "Policies": Match.object_like(
                {"SignInPolicy": {"AllowedFirstAuthFactors": ["PASSWORD"]}}
            ),
        },
    )


def test_ses_email_sends_from_the_zone_and_allows_email_otp(ses: Template) -> None:
    ses.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "EmailConfiguration": {
                "EmailSendingAccount": "DEVELOPER",
                "From": "Chocala <no-reply@dev.example.com>",
                "SourceArn": "arn:aws:ses:eu-west-1:111111111111:identity/dev.example.com",
            },
            "Policies": Match.object_like(
                {"SignInPolicy": {"AllowedFirstAuthFactors": ["PASSWORD", "EMAIL_OTP"]}}
            ),
        },
    )


def test_email_identity_is_the_zone(dev: Template) -> None:
    dev.has_resource_properties("AWS::SES::EmailIdentity", {"EmailIdentity": "dev.example.com"})


def test_email_identity_writes_its_dkim_records_in_the_zone(dev: Template) -> None:
    records = dev.find_resources("AWS::Route53::RecordSet", {"Properties": {"Type": "CNAME"}})
    assert records, "no DKIM record in the template"

    for index, record in enumerate(records.values(), start=1):
        assert record["Properties"] == {
            "HostedZoneId": TEST_ZONE_ID,
            "Name": {"Fn::GetAtt": [EMAIL_IDENTITY, f"DkimDNSTokenName{index}"]},
            "ResourceRecords": [{"Fn::GetAtt": [EMAIL_IDENTITY, f"DkimDNSTokenValue{index}"]}],
            "TTL": "1800",
            "Type": "CNAME",
        }


def test_email_identity_bounces_through_the_mail_subdomain(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::SES::EmailIdentity",
        {
            "EmailIdentity": "dev.example.com",
            "MailFromAttributes": {"MailFromDomain": "mail.dev.example.com"},
        },
    )


def test_mail_subdomain_has_the_ses_mx_and_spf_records(dev: Template) -> None:
    records = dev.find_resources(
        "AWS::Route53::RecordSet", {"Properties": {"Name": "mail.dev.example.com."}}
    )

    assert [record["Properties"] for record in records.values()] == [
        {
            "HostedZoneId": TEST_ZONE_ID,
            "Name": "mail.dev.example.com.",
            "ResourceRecords": ["10 feedback-smtp.eu-west-1.amazonses.com"],
            "TTL": "1800",
            "Type": "MX",
        },
        {
            "HostedZoneId": TEST_ZONE_ID,
            "Name": "mail.dev.example.com.",
            "ResourceRecords": ['"v=spf1 include:amazonses.com ~all"'],
            "TTL": "1800",
            "Type": "TXT",
        },
    ]


def test_zone_publishes_a_quarantine_dmarc_policy(dev: Template) -> None:
    records = dev.find_resources(
        "AWS::Route53::RecordSet", {"Properties": {"Name": "_dmarc.dev.example.com."}}
    )

    assert [record["Properties"] for record in records.values()] == [
        {
            "HostedZoneId": TEST_ZONE_ID,
            "Name": "_dmarc.dev.example.com.",
            "ResourceRecords": ['"v=DMARC1; p=quarantine"'],
            "TTL": "1800",
            "Type": "TXT",
        }
    ]


def test_user_notification_log_group_is_vended_unencrypted_and_kept_three_months(
    dev: Template,
) -> None:
    dev.has_resource(
        "AWS::Logs::LogGroup",
        {
            "DeletionPolicy": "Retain",
            "UpdateReplacePolicy": "Retain",
            "Properties": Match.object_like(
                {
                    "LogGroupName": (
                        "/aws/vendedlogs/cognito/chocala-development/user-notification"
                    ),
                    "RetentionInDays": 90,
                    # Cognito cannot deliver logs to a KMS-encrypted log group
                    "KmsKeyId": Match.absent(),
                }
            ),
        },
    )


def test_user_pool_delivers_its_email_errors_to_the_log_group(dev: Template) -> None:
    deliveries = dev.find_resources("AWS::Cognito::LogDeliveryConfiguration")

    assert [delivery["Properties"] for delivery in deliveries.values()] == [
        {
            "LogConfigurations": [
                {
                    # The log group ARN without the ":*" suffix: Cognito rejects it
                    "CloudWatchLogsConfiguration": {
                        "LogGroupArn": {
                            "Fn::Join": [
                                "",
                                [
                                    "arn:aws:logs:eu-west-1:111111111111:log-group:",
                                    {"Ref": USER_NOTIFICATION_LOG_GROUP},
                                ],
                            ]
                        }
                    },
                    "EventSource": "userNotification",
                    "LogLevel": "ERROR",
                }
            ],
            "UserPoolId": {"Ref": USER_POOL},
        }
    ]


def test_exposes_the_user_notification_log_group_to_the_dashboard() -> None:
    stack = _build(create_config())

    assert stack.resolve(stack.user_notification_log_group.log_group_name) == {
        "Ref": USER_NOTIFICATION_LOG_GROUP
    }


def test_prefix_domain_uses_managed_login(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPoolDomain",
        {
            "Domain": "example-development",
            "ManagedLoginVersion": 2,
            "UserPoolId": {"Ref": USER_POOL},
        },
    )


def test_custom_domain_adds_a_domain_and_its_alias(custom: Template) -> None:
    custom.resource_count_is("AWS::Cognito::UserPool", 1)
    custom.resource_count_is("AWS::Cognito::UserPoolDomain", 2)
    custom.resource_count_is("AWS::SES::EmailIdentity", 1)
    custom.resource_count_is("AWS::Route53::RecordSet", 7)
    custom.resource_count_is("AWS::SSM::Parameter", 4)


def test_custom_domain_keeps_the_prefix_domain(custom: Template) -> None:
    custom.has_resource_properties(
        "AWS::Cognito::UserPoolDomain",
        {
            "Domain": "example-development",
            "ManagedLoginVersion": 2,
            "UserPoolId": {"Ref": USER_POOL},
        },
    )


def test_custom_domain_uses_the_wildcard_certificate_from_us_east_1(custom: Template) -> None:
    domain = custom.find_resources("AWS::Cognito::UserPoolDomain")[CUSTOM_DOMAIN]

    assert domain["Properties"] == {
        "CustomDomainConfig": {
            "CertificateArn": {
                "Fn::GetStackOutput": {
                    "StackName": "PlatformGlobal-development",
                    "Region": "us-east-1",
                    "OutputName": "PublishOutputRefWildcardCertificate25A2E830A7A5D301",
                }
            }
        },
        "Domain": "auth.dev.example.com",
        "ManagedLoginVersion": 2,
        "UserPoolId": {"Ref": USER_POOL},
    }


def test_custom_domain_has_an_alias_record_in_the_zone(custom: Template) -> None:
    aliases = custom.find_resources("AWS::Route53::RecordSet", {"Properties": {"Type": "A"}})
    cloudfront_zone_map = "AWSCloudFrontPartitionHostedZoneIdMap"

    assert [alias["Properties"] for alias in aliases.values()] == [
        {
            "AliasTarget": {
                "DNSName": {"Fn::GetAtt": [CUSTOM_DOMAIN, "CloudFrontDistribution"]},
                "HostedZoneId": {
                    "Fn::FindInMap": [cloudfront_zone_map, {"Ref": "AWS::Partition"}, "zoneId"]
                },
            },
            "HostedZoneId": TEST_ZONE_ID,
            "Name": "auth.dev.example.com.",
            "Type": "A",
        }
    ]
    # CloudFront's fixed hosted zone ID: Cognito custom domains are CloudFront-backed
    custom.has_mapping(cloudfront_zone_map, {"aws": {"zoneId": "Z2FDTNDATAQYW2"}})


def test_publishes_the_cognito_contract(dev: Template) -> None:
    assert _parameters(dev) == {
        "/avila-labs/development/cdk-platform-infra/cognito/user-pool-id": {"Ref": USER_POOL},
        "/avila-labs/development/cdk-platform-infra/cognito/user-pool-arn": {
            "Fn::GetAtt": [USER_POOL, "Arn"]
        },
        "/avila-labs/development/cdk-platform-infra/cognito/issuer-url": {
            "Fn::Join": ["", ["https://cognito-idp.eu-west-1.amazonaws.com/", {"Ref": USER_POOL}]]
        },
        "/avila-labs/development/cdk-platform-infra/cognito/domain": (
            "example-development.auth.eu-west-1.amazoncognito.com"
        ),
    }


def test_custom_domain_publishes_itself_as_the_cognito_domain(custom: Template) -> None:
    assert _parameters(custom) == {
        "/avila-labs/development/cdk-platform-infra/cognito/user-pool-id": {"Ref": USER_POOL},
        "/avila-labs/development/cdk-platform-infra/cognito/user-pool-arn": {
            "Fn::GetAtt": [USER_POOL, "Arn"]
        },
        "/avila-labs/development/cdk-platform-infra/cognito/issuer-url": {
            "Fn::Join": ["", ["https://cognito-idp.eu-west-1.amazonaws.com/", {"Ref": USER_POOL}]]
        },
        "/avila-labs/development/cdk-platform-infra/cognito/domain": "auth.dev.example.com",
    }


def test_resources_are_tagged(dev: Template) -> None:
    dev.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "UserPoolTags": {
                "Environment": "DEVELOPMENT",
                "ManagedBy": "cdk",
                "Project": "cdk-platform-infra",
            }
        },
    )


def test_logical_ids_never_change(dev: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(dev.to_json()["Resources"]) == {
        "CognitoDomainParameterAB13218C",
        "DmarcRecord17E400DB",
        EMAIL_IDENTITY,
        "EmailIdentityDkimDnsToken1BA32ACB3",
        "EmailIdentityDkimDnsToken2BBEBB8EC",
        "EmailIdentityDkimDnsToken3BB5E8A49",
        "EmailIdentityMailFromMxRecordCEAAECD0",
        "EmailIdentityMailFromTxtRecordE6B5E5D0",
        "IssuerUrlParameter63AEE8A4",
        "PrefixDomain15043229",
        USER_POOL,
        "UserNotificationLogDelivery",
        USER_NOTIFICATION_LOG_GROUP,
        "UserPoolArnParameter78D8D44D",
        "UserPoolIdParameter574506B4",
    }


def test_custom_domain_logical_ids_never_change(custom: Template) -> None:
    # Renaming a construct ID makes CloudFormation replace the resource
    assert set(custom.to_json()["Resources"]) == {
        "CognitoDomainParameterAB13218C",
        CUSTOM_DOMAIN,
        "CustomDomainAlias28E1FE2E",
        "DmarcRecord17E400DB",
        EMAIL_IDENTITY,
        "EmailIdentityDkimDnsToken1BA32ACB3",
        "EmailIdentityDkimDnsToken2BBEBB8EC",
        "EmailIdentityDkimDnsToken3BB5E8A49",
        "EmailIdentityMailFromMxRecordCEAAECD0",
        "EmailIdentityMailFromTxtRecordE6B5E5D0",
        "IssuerUrlParameter63AEE8A4",
        "PrefixDomain15043229",
        USER_POOL,
        "UserNotificationLogDelivery",
        USER_NOTIFICATION_LOG_GROUP,
        "UserPoolArnParameter78D8D44D",
        "UserPoolIdParameter574506B4",
    }
