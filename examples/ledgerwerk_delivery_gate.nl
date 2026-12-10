# @rule release-ready
# @description A release is ready when implementation, validation, requirements, review, and release notes are complete with no active freeze.
{release} is delivery-ready if
    {release} has completed implementation and
    {release} has passed validation and
    {release} has accepted requirements and
    {release} has approved review and
    {release} has complete release notes and
    not {release} is frozen.

# @rule validation-blocker
# @description Report required validation evidence that is not present.
{release} has blocker "validation incomplete" if
    {release} requires validation and
    not {release} has passed validation.

# @rule requirements-blocker
# @description Report missing accepted requirements evidence.
{release} has blocker "requirements incomplete" if
    {release} requires accepted requirements and
    not {release} has accepted requirements.

# @rule review-blocker
# @description Report missing approval from the required review.
{release} has blocker "review missing" if
    {release} requires review and
    not {release} has approved review.

# @rule notes-blocker
# @description Report incomplete release notes when they are required.
{release} has blocker "release notes incomplete" if
    {release} requires release notes and
    not {release} has complete release notes.

# @rule freeze-blocker
# @description Report an active release freeze.
{release} has blocker "release freeze active" if
    {release} is frozen.
