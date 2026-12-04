from typing import Any

from aws_cdk import RemovalPolicy, Stack, Tags
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_secretsmanager as secretsmanager
from aws_cdk import aws_ssm as ssm
from aws_cdk.aws_wafv2 import CfnIPSet, CfnWebACL
from constructs import Construct

from infra.config.environment import EnvironmentConfig


class PlatformGlobalStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        zone = route53.HostedZone.from_hosted_zone_attributes(
            self,
            "Zone",
            hosted_zone_id=environment_config.zone.zone_id,
            zone_name=environment_config.zone.zone_name,
        )

        self.certificate = acm.Certificate(
            self,
            "WildcardCertificate",
            domain_name=f"*.{environment_config.zone.zone_name}",
            subject_alternative_names=[environment_config.zone.zone_name],
            validation=acm.CertificateValidation.from_dns(zone),
        )

        ssm.StringParameter(
            self,
            "WildcardCertificateArnParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/acm/wildcard-certificate-arn",
            string_value=self.certificate.certificate_arn,
        )

        origin_verify_secret = secretsmanager.Secret(
            self,
            "OriginVerifySecret",
            secret_name=f"avila-labs/{environment_config.env_slug}/cdk-platform-infra/waf/origin-verify",
            description="Value of the x-amzn-waf-origin-verify header added by the Amplify web ACL",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                password_length=64,
                exclude_punctuation=True,
            ),
            replica_regions=[secretsmanager.ReplicaRegion(region=environment_config.region)],
            removal_policy=RemovalPolicy.RETAIN,
        )

        self._create_waf_amplify(environment_config=environment_config, origin_verify_secret=origin_verify_secret)

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")

    def _create_waf_amplify(
        self,
        environment_config: EnvironmentConfig,
        origin_verify_secret: secretsmanager.Secret,
    ) -> None:
        web_acl_arn = "none"
        if environment_config.waf.enabled:
            web_acl_name = f"amplify-{environment_config.env_slug}"

            blocked_ipv4 = CfnIPSet(
                self,
                "BlockedIpv4",
                name=f"{web_acl_name}-blocked-ipv4",
                scope="CLOUDFRONT",
                ip_address_version="IPV4",
                addresses=list(environment_config.waf.blocked_ipv4),
            )

            blocked_ipv6 = CfnIPSet(
                self,
                "BlockedIpv6",
                name=f"{web_acl_name}-blocked-ipv6",
                scope="CLOUDFRONT",
                ip_address_version="IPV6",
                addresses=list(environment_config.waf.blocked_ipv6),
            )
            # insert / enforce: block forged x-amzn-waf-* headers and add the real one
            origin_verify_rules: list[CfnWebACL.RuleProperty] = []
            default_action = CfnWebACL.DefaultActionProperty(allow={})
            if environment_config.waf.origin_verify != "off":
                origin_verify_rules = [
                    CfnWebACL.RuleProperty(
                        name="BlockSpoofedWafHeaders",
                        priority=0,
                        action=CfnWebACL.RuleActionProperty(block={}),
                        statement=CfnWebACL.StatementProperty(
                            byte_match_statement=CfnWebACL.ByteMatchStatementProperty(
                                field_to_match=CfnWebACL.FieldToMatchProperty(
                                    headers=CfnWebACL.HeadersProperty(
                                        match_pattern=CfnWebACL.HeaderMatchPatternProperty(all={}),
                                        match_scope="KEY",
                                        oversize_handling="MATCH",
                                    )
                                ),
                                positional_constraint="STARTS_WITH",
                                search_string="x-amzn-waf-",
                                text_transformations=[CfnWebACL.TextTransformationProperty(priority=0, type="LOWERCASE")],
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="BlockSpoofedWafHeaders",
                            sampled_requests_enabled=True,
                        ),
                    )
                ]
                # WAF prefixes the name: the API receives x-amzn-waf-origin-verify
                default_action = CfnWebACL.DefaultActionProperty(
                    allow=CfnWebACL.AllowActionProperty(
                        custom_request_handling=CfnWebACL.CustomRequestHandlingProperty(
                            insert_headers=[
                                CfnWebACL.CustomHTTPHeaderProperty(
                                    name="origin-verify",
                                    value=origin_verify_secret.secret_value.unsafe_unwrap(),
                                )
                            ]
                        )
                    )
                )

            # BlockSpoofedWafHeaders and BlockedIps keep blocking: counting them lets forged headers and listed IPs through
            rate_limit_action = CfnWebACL.RuleActionProperty(block={})
            managed_group_override = CfnWebACL.OverrideActionProperty(none={})
            if environment_config.waf.rules_action == "count":
                rate_limit_action = CfnWebACL.RuleActionProperty(count={})
                managed_group_override = CfnWebACL.OverrideActionProperty(count={})

            outside_build_assets = CfnWebACL.StatementProperty(
                not_statement=CfnWebACL.NotStatementProperty(
                    statement=CfnWebACL.StatementProperty(
                        byte_match_statement=CfnWebACL.ByteMatchStatementProperty(
                            field_to_match=CfnWebACL.FieldToMatchProperty(uri_path={}),
                            positional_constraint="STARTS_WITH",
                            search_string="/_next/static/",
                            text_transformations=[CfnWebACL.TextTransformationProperty(priority=0, type="NONE")],
                        )
                    )
                )
            )

            web_acl = CfnWebACL(
                self,
                "AmplifyWebAcl",
                name=web_acl_name,
                scope="CLOUDFRONT",
                default_action=default_action,
                visibility_config=CfnWebACL.VisibilityConfigProperty(
                    cloud_watch_metrics_enabled=True,
                    metric_name=web_acl_name,
                    sampled_requests_enabled=True,
                ),
                rules=[
                    *origin_verify_rules,
                    CfnWebACL.RuleProperty(
                        name="BlockedIps",
                        priority=1,
                        action=CfnWebACL.RuleActionProperty(block={}),
                        statement=CfnWebACL.StatementProperty(
                            or_statement=CfnWebACL.OrStatementProperty(
                                statements=[
                                    CfnWebACL.StatementProperty(
                                        ip_set_reference_statement=CfnWebACL.IPSetReferenceStatementProperty(arn=blocked_ipv4.attr_arn)
                                    ),
                                    CfnWebACL.StatementProperty(
                                        ip_set_reference_statement=CfnWebACL.IPSetReferenceStatementProperty(arn=blocked_ipv6.attr_arn)
                                    ),
                                ]
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="BlockedIps",
                            sampled_requests_enabled=True,
                        ),
                    ),
                    CfnWebACL.RuleProperty(
                        name="RateLimitPerIp",
                        priority=2,
                        action=rate_limit_action,
                        statement=CfnWebACL.StatementProperty(
                            rate_based_statement=CfnWebACL.RateBasedStatementProperty(
                                limit=environment_config.waf.rate_limit,
                                aggregate_key_type="IP",
                                evaluation_window_sec=environment_config.waf.rate_window_sec,
                                scope_down_statement=outside_build_assets,
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="RateLimitPerIp",
                            sampled_requests_enabled=True,
                        ),
                    ),
                    CfnWebACL.RuleProperty(
                        name="AWSManagedRulesAmazonIpReputationList",
                        priority=3,
                        override_action=managed_group_override,
                        statement=CfnWebACL.StatementProperty(
                            managed_rule_group_statement=CfnWebACL.ManagedRuleGroupStatementProperty(
                                vendor_name="AWS", name="AWSManagedRulesAmazonIpReputationList"
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="AWSManagedRulesAmazonIpReputationList",
                            sampled_requests_enabled=True,
                        ),
                    ),
                    CfnWebACL.RuleProperty(
                        name="AWSManagedRulesKnownBadInputsRuleSet",
                        priority=4,
                        override_action=managed_group_override,
                        statement=CfnWebACL.StatementProperty(
                            managed_rule_group_statement=CfnWebACL.ManagedRuleGroupStatementProperty(
                                vendor_name="AWS", name="AWSManagedRulesKnownBadInputsRuleSet"
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="AWSManagedRulesKnownBadInputsRuleSet",
                            sampled_requests_enabled=True,
                        ),
                    ),
                    CfnWebACL.RuleProperty(
                        name="AWSManagedRulesCommonRuleSet",
                        priority=5,
                        override_action=managed_group_override,
                        statement=CfnWebACL.StatementProperty(
                            managed_rule_group_statement=CfnWebACL.ManagedRuleGroupStatementProperty(
                                vendor_name="AWS",
                                name="AWSManagedRulesCommonRuleSet",
                                # Next.js server actions send bodies over 8 KB: count, don't block
                                rule_action_overrides=[
                                    CfnWebACL.RuleActionOverrideProperty(
                                        name="SizeRestrictions_BODY",
                                        action_to_use=CfnWebACL.RuleActionProperty(count={}),
                                    )
                                ],
                            )
                        ),
                        visibility_config=CfnWebACL.VisibilityConfigProperty(
                            cloud_watch_metrics_enabled=True,
                            metric_name="AWSManagedRulesCommonRuleSet",
                            sampled_requests_enabled=True,
                        ),
                    ),
                ],
            )
            web_acl_arn = web_acl.attr_arn

        # web-subscriptions attaches the web ACL only when this is not "none"
        ssm.StringParameter(
            self,
            "AmplifyWebAclArnParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/waf/amplify-web-acl-arn",
            string_value=web_acl_arn,
        )
