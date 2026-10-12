from typing import Any

from aws_cdk import RemovalPolicy, Stack, Tags
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_route53 as route53
from aws_cdk import aws_ses as ses
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from infra.config.environment import EnvironmentConfig


class PlatformAuthStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        environment_config: EnvironmentConfig,
        **kwargs: Any,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        zone_name = environment_config.zone.zone_name
        # SES needs a public zone to write its DKIM records
        zone = route53.PublicHostedZone.from_public_hosted_zone_attributes(
            self,
            "Zone",
            hosted_zone_id=environment_config.zone.zone_id,
            zone_name=zone_name,
        )
        ses.EmailIdentity(self, "EmailIdentity", identity=ses.Identity.public_hosted_zone(zone))

        cognito_user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name=f"chocala-{environment_config.env_slug}",
            feature_plan=cognito.FeaturePlan.ESSENTIALS,
            sign_in_aliases=cognito.SignInAliases(
                username=True,
                email=True,
                phone=True,
            ),
            enable_sms_role=False,
            self_sign_up_enabled=True,
            sign_in_case_sensitive=False,
            user_verification=cognito.UserVerificationConfig(
                email_style=cognito.VerificationEmailStyle.LINK,
                email_subject="Confirm your Chocala account",
                email_body=(
                    "Confirm your email to activate your Chocala account: {##Confirm my email##}"
                ),
            ),
            email=(
                cognito.UserPoolEmail.with_ses(
                    from_email=f"no-reply@{zone_name}",
                    from_name="Chocala",
                    ses_region=self.region,
                    ses_verified_domain=zone_name,
                )
                if environment_config.cognito.ses_email_enabled
                else cognito.UserPoolEmail.with_cognito()
            ),
            keep_original=cognito.KeepOriginalAttrs(email=True),
            sign_in_policy=cognito.SignInPolicy(
                allowed_first_auth_factors=cognito.AllowedFirstAuthFactors(
                    password=True,
                    email_otp=environment_config.cognito.email_otp_enabled,
                )
            ),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True)
            ),
            password_policy=cognito.PasswordPolicy(
                min_length=12,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=False,
            ),
            mfa=cognito.Mfa.OPTIONAL,
            mfa_second_factor=cognito.MfaSecondFactor(sms=False, otp=True),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            deletion_protection=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        cognito.UserPoolDomain(
            self,
            "PrefixDomain",
            user_pool=cognito_user_pool,
            cognito_domain=cognito.CognitoDomainOptions(
                domain_prefix=environment_config.cognito.prefix_domain
            ),
            managed_login_version=cognito.ManagedLoginVersion.NEWER_MANAGED_LOGIN,
        )

        ssm.StringParameter(
            self,
            "UserPoolIdParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/cognito/user-pool-id",
            string_value=cognito_user_pool.user_pool_id,
        )

        ssm.StringParameter(
            self,
            "UserPoolArnParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/cognito/user-pool-arn",
            string_value=cognito_user_pool.user_pool_arn,
        )

        ssm.StringParameter(
            self,
            "IssuerUrlParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/cognito/issuer-url",
            string_value=f"https://cognito-idp.{self.region}.amazonaws.com/{cognito_user_pool.user_pool_id}",
        )

        ssm.StringParameter(
            self,
            "CognitoDomainParameter",
            parameter_name=f"/avila-labs/{environment_config.env_slug}/cdk-platform-infra/cognito/domain",
            string_value=f"{environment_config.cognito.prefix_domain}.auth.{self.region}.amazoncognito.com",
        )

        Tags.of(self).add("Project", "cdk-platform-infra")
        Tags.of(self).add("Environment", environment_config.env)
        Tags.of(self).add("ManagedBy", "cdk")
