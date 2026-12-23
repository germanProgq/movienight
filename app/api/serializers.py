"""Превращают объекты из app/domain в словари для JSON."""


def movie_json(movie):
    return {
        "imdb_id": movie.imdb_id,
        "title": movie.title,
        "year": movie.year,
        "poster_url": movie.poster_url,
    }


def nomination_json(night, nomination):
    names = {member.id: member.display_name for member in night.members}
    return {
        "id": nomination.id,
        "movie": movie_json(nomination.movie),
        "nominated_by": names[nomination.member_id],
    }


def night_json(night, member):
    """Вечер глазами конкретного участника: его роль, права и голос."""
    vote = night.get_vote(member.id)
    return {
        "id": night.id,
        "title": night.title,
        "date": night.date,
        "invite_code": night.invite_code,
        "status": night.status,
        "role": member.role,
        "permissions": sorted(member.permissions()),
        "members_count": len(night.members),
        "films_count": len(night.nominations),
        "votes_count": len(night.votes),
        "my_vote": vote.nomination_id if vote else None,
        "winner": movie_json(night.get_nomination(night.winner_id).movie) if night.winner_id else None,
    }


def results_json(night, results):
    films = [{**film, "nomination": nomination_json(night, film["nomination"])} for film in results["films"]]
    return {**results, "films": films}
