// Gives an avatar the skin that she feels another's hand by. Put it beside Rays.cs, select the
// avatar in the scene and choose "Vanessa / Give it touch". A second time only puts it right.

using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Dynamics.Contact.Components;

public static class Touch
{
    const string Name = "Touch_";

    // Where, on what bone, how far from it (right, up, forward) and how wide, in metres.
    // Seven keep the avatar in the best rank of contacts.
    static readonly (string name, HumanBodyBones bone, Vector3 off, float wide)[] Places =
    {
        ("Head", HumanBodyBones.Head, new Vector3(0, .17f, -.01f), .12f),
        ("Face", HumanBodyBones.Head, new Vector3(0, .07f, .08f), .07f),
        ("LeftShoulder", HumanBodyBones.LeftUpperArm, new Vector3(0, .02f, 0), .08f),
        ("RightShoulder", HumanBodyBones.RightUpperArm, new Vector3(0, .02f, 0), .08f),
        ("Back", HumanBodyBones.Chest, new Vector3(0, .05f, -.14f), .12f),
        ("LeftHand", HumanBodyBones.LeftHand, new Vector3(-.05f, 0, 0), .07f),
        ("RightHand", HumanBodyBones.RightHand, new Vector3(.05f, 0, 0), .07f),
    };

    [MenuItem("Vanessa/Give it touch")]
    internal static void Give()
    {
        var chosen = Selection.activeGameObject;
        var avatar = chosen ? chosen.GetComponentInParent<VRCAvatarDescriptor>() : null;
        avatar = avatar ? avatar : UnityEngine.Object.FindObjectOfType<VRCAvatarDescriptor>();
        if (!avatar) throw new InvalidOperationException("There is no avatar in the scene.");
        foreach (var old in avatar.GetComponentsInChildren<VRCContactReceiver>(true)
                     .Where(r => r.name.StartsWith(Name)).ToArray())
            Undo.DestroyObjectImmediate(old.gameObject);
        foreach (var place in Places) Hang(avatar, place.name, place.bone, place.off, place.wide);
        var names = Places.Select(p => Name + p.name).ToArray();
        Rays.Animate(avatar, names);
        Rays.Tell(avatar, names);
        EditorUtility.SetDirty(avatar);
        AssetDatabase.SaveAssets();
        Debug.Log($"{avatar.name} feels a touch in {names.Length} places.");
    }

    static void Hang(VRCAvatarDescriptor avatar, string name, HumanBodyBones bone, Vector3 off, float wide)
    {
        var on = avatar.GetComponent<Animator>().GetBoneTransform(bone);
        var spot = new GameObject(Name + name).transform;
        Undo.RegisterCreatedObjectUndo(spot.gameObject, "Touch");
        spot.SetParent(on, false);
        spot.SetPositionAndRotation(on.position + avatar.transform.rotation * off, avatar.transform.rotation);
        var skin = spot.gameObject.AddComponent<VRCContactReceiver>();
        skin.shapeType = ContactBase.ShapeType.Sphere;
        skin.radius = wide / spot.lossyScale.x;
        // The hands of the others, never her own; and nobody but her has to reckon it.
        skin.collisionTags = new List<string> { "Hand", "Finger" };
        skin.allowSelf = false;
        skin.allowOthers = true;
        skin.localOnly = true;
        // How near the hand is: so stroking differs from a hand that only lies there.
        skin.receiverType = ContactReceiver.ReceiverType.Proximity;
        skin.parameter = Name + name;
    }
}
